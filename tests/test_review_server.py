import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


TOOLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools"))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import review_server
from json_storage import read_json, update_json


def document(*pointers):
    return {"Text Address": 0, "pointers": list(pointers)}


def pointer(text="", **extra):
    result = {"Type": "Text", "Original Text": "Japanese", "New Text": text}
    result.update(extra)
    return result


class ReviewServerTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.data_dir = os.path.join(self.tempdir.name, "working")
        self.variant_dir = os.path.join(self.tempdir.name, "variant")
        os.mkdir(self.data_dir)
        os.mkdir(self.variant_dir)
        self.old_data_dir = review_server.DATA_DIR
        self.old_version_dirs = review_server.VERSION_DIRS
        review_server.DATA_DIR = self.data_dir
        review_server.VERSION_DIRS = [self.variant_dir]
        review_server.app.config.update(TESTING=True)

    def tearDown(self):
        review_server.DATA_DIR = self.old_data_dir
        review_server.VERSION_DIRS = self.old_version_dirs
        self.tempdir.cleanup()

    def write(self, directory, data, name="scene.json"):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="shiftjis") as output:
            json.dump(data, output, ensure_ascii=False, indent=4)
        return path

    def read_working(self):
        return read_json(os.path.join(self.data_dir, "scene.json"), "shiftjis")

    def test_save_nonempty_clears_forced_empty_and_blank_is_explicit(self):
        self.write(self.data_dir, document(pointer("", _force_empty=True)))
        client = review_server.app.test_client()

        response = client.post("/api/save", json={
            "file": "scene.json", "id": 0, "new_text": "Edited", "status": "approved",
        })
        self.assertEqual(response.status_code, 200)
        saved = self.read_working()["pointers"][0]
        self.assertEqual(saved["New Text"], "Edited")
        self.assertNotIn("_force_empty", saved)
        self.assertEqual(saved["Status"], "approved")

        response = client.post("/api/save", json={
            "file": "scene.json", "id": 0, "new_text": "",
        })
        self.assertEqual(response.status_code, 200)
        saved = self.read_working()["pointers"][0]
        self.assertEqual(saved["New Text"], "")
        self.assertTrue(saved["_force_empty"])

    def test_copy_variant_clears_forced_empty_and_preserves_blank_continuation(self):
        self.write(self.data_dir, document(pointer("", _force_empty=True)))
        self.write(self.variant_dir, document(pointer("Variant text")))
        client = review_server.app.test_client()

        response = client.post("/api/copy_variant", json={
            "file": "scene.json", "id": 0, "dir": self.variant_dir,
        })
        self.assertEqual(response.status_code, 200)
        copied = self.read_working()["pointers"][0]
        self.assertEqual(copied["New Text"], "Variant text")
        self.assertNotIn("_force_empty", copied)

        self.write(self.variant_dir, document(pointer("", _force_empty=True, **{"MT Text": "Do not copy"})))
        response = client.post("/api/copy_variant", json={
            "file": "scene.json", "id": 0, "dir": self.variant_dir,
        })
        self.assertEqual(response.status_code, 200)
        copied = self.read_working()["pointers"][0]
        self.assertEqual(copied["New Text"], "")
        self.assertTrue(copied["_force_empty"])

    def test_translate_nonempty_clears_forced_empty(self):
        self.write(self.data_dir, document(pointer("", _force_empty=True)))
        client = review_server.app.test_client()
        with patch.object(review_server, "get_engine", return_value=(object(), {}, [])), \
             patch("translate.translate_string", return_value="Machine text"):
            response = client.post("/api/translate_line", json={"file": "scene.json", "id": 0})

        self.assertEqual(response.status_code, 200)
        translated = self.read_working()["pointers"][0]
        self.assertEqual(translated["New Text"], "Machine text")
        self.assertEqual(translated["MT Text"], "Machine text")
        self.assertNotIn("_force_empty", translated)

    def test_concurrent_updates_keep_both_rows(self):
        path = self.write(self.data_dir, document(pointer("one"), pointer("two")))
        start = threading.Barrier(3)

        def change(index, value):
            start.wait()

            def mutate(data):
                # With no whole-operation lock both threads would load the old
                # document, sleep here, and one write would discard the other.
                time.sleep(0.08)
                data["pointers"][index]["New Text"] = value

            update_json(path, "shiftjis", mutate)

        first = threading.Thread(target=change, args=(0, "first"))
        second = threading.Thread(target=change, args=(1, "second"))
        first.start()
        second.start()
        start.wait()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        saved = read_json(path, "shiftjis")["pointers"]
        self.assertEqual([row["New Text"] for row in saved], ["first", "second"])

    def test_translation_does_not_overwrite_a_same_row_edit_while_waiting(self):
        self.write(self.data_dir, document(pointer("Old")))
        started = threading.Event()
        release = threading.Event()
        result = {}

        def delayed_translation(*_args):
            started.set()
            self.assertTrue(release.wait(2))
            return "Machine text"

        def translate_request():
            with review_server.app.test_client() as client:
                result["response"] = client.post(
                    "/api/translate_line", json={"file": "scene.json", "id": 0})

        with patch.object(review_server, "get_engine", return_value=(object(), {}, [])), \
             patch("translate.translate_string", side_effect=delayed_translation):
            worker = threading.Thread(target=translate_request)
            worker.start()
            self.assertTrue(started.wait(2))
            with review_server.app.test_client() as client:
                save_response = client.post("/api/save", json={
                    "file": "scene.json", "id": 0, "new_text": "Manual edit",
                })
            self.assertEqual(save_response.status_code, 200)
            release.set()
            worker.join(2)

        self.assertFalse(worker.is_alive())
        self.assertEqual(result["response"].status_code, 409)
        saved = self.read_working()["pointers"][0]
        self.assertEqual(saved["New Text"], "Manual edit")
        self.assertNotIn("_force_empty", saved)


if __name__ == "__main__":
    unittest.main()
