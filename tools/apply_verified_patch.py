#!/usr/bin/env python3
"""Apply a candidate only when input, patch, and output hashes match its manifest."""
import argparse
from contextlib import contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import shutil


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


@contextmanager
def normalized_input(source, manifest, patch_directory=None):
    """Accept the exact dump, or an explicitly allowed uniformly padded copy."""
    expected = manifest['patch_input']
    size = source.stat().st_size
    alternates = [item for item in manifest.get('alternate_inputs', []) if item['patch_input']['bytes'] == size]
    if alternates:
        original_hash = sha256(source)
        alternate = next((item for item in alternates if item['patch_input']['sha256'] == original_hash), None)
        if alternate:
            import bsdiff4
            conversion = Path(patch_directory) / alternate['patch']['path']
            if sha256(conversion) != alternate['patch']['sha256']:
                raise ValueError('Input conversion patch checksum mismatch; no output written.')
            with tempfile.TemporaryDirectory(prefix='ouran-layout-') as directory:
                normalized = Path(directory) / 'canonical.nds'
                bsdiff4.file_patch(str(source), str(normalized), str(conversion))
                if normalized.stat().st_size != expected['bytes'] or sha256(normalized) != expected['sha256']:
                    raise ValueError('Input conversion failed verification; no output written.')
                yield normalized
            return
    canonical_size = expected.get('bytes', size)
    padded_sizes = manifest.get('input_normalization', {}).get('padded_bytes', [])
    if size != canonical_size and size not in padded_sizes:
        raise ValueError('Input ROM size is unsupported; no output written.')
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        remaining = canonical_size
        while remaining:
            chunk = stream.read(min(1024 * 1024, remaining))
            if not chunk:
                raise ValueError('Input ROM is truncated; no output written.')
            digest.update(chunk)
            remaining -= len(chunk)
        if digest.hexdigest() != expected['sha256']:
            raise ValueError('Input ROM does not match the required SHA256; no output written.')
        padding_byte = None
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            if padding_byte is None:
                padding_byte = chunk[0]
            if padding_byte not in (0, 255) or chunk != bytes([padding_byte]) * len(chunk):
                raise ValueError('Input ROM has unrecognized trailing data; no output written.')
    if size == canonical_size:
        yield source
    else:
        with tempfile.TemporaryDirectory(prefix='ouran-normalized-') as directory:
            normalized = Path(directory) / 'input.nds'
            with source.open('rb') as src, normalized.open('xb') as dst:
                remaining = canonical_size
                while remaining:
                    chunk = src.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ValueError('Input ROM changed during patching.')
                    dst.write(chunk)
                    remaining -= len(chunk)
            if sha256(normalized) != expected['sha256']:
                raise ValueError('Input ROM changed during patching.')
            yield normalized


def publish_verified(temporary, output):
    """Publish without overwrite, including on FAT32 without hard-link support."""
    try:
        os.link(temporary, output)
        return
    except OSError as exc:
        if exc.errno not in (errno.EPERM, errno.EACCES, errno.EXDEV, errno.ENOSYS, errno.EOPNOTSUPP):
            raise
    # Exclusive creation keeps the no-overwrite guarantee on filesystems
    # without hard links. Only remove an output this operation created.
    with open(output, 'xb') as destination:
        try:
            with open(temporary, 'rb') as source:
                shutil.copyfileobj(source, destination, 1024 * 1024)
            destination.flush()
            os.fsync(destination.fileno())
        except BaseException:
            destination.close()
            os.unlink(output)
            raise


def apply(source, output, manifest_path):
    import bsdiff4
    source, output, manifest_path = map(Path, (source, output, manifest_path))
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    patch = manifest_path.parent / manifest['patch']['path']
    if output.exists():
        raise ValueError(f'Output already exists: {output}')
    if sha256(patch) != manifest['patch']['sha256']:
        raise ValueError('Patch checksum mismatch; no output written.')
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.ouran-patch-', dir=output.parent)
    os.close(fd)
    try:
        with normalized_input(source, manifest, manifest_path.parent) as normalized:
            bsdiff4.file_patch(str(normalized), temporary, str(patch))
        if sha256(temporary) != manifest['output_rom']['sha256']:
            raise ValueError('Patched ROM checksum mismatch; no output written.')
        publish_verified(temporary, output)
    finally:
        os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    try:
        apply(args.input, args.output, args.manifest)
    except ImportError:
        parser.exit(1, 'Install the patch dependency first: python -m pip install bsdiff4==1.2.6\n')
    except (ValueError, OSError) as exc:
        parser.exit(1, f'{exc}\n')
    print(f'Verified ROM written to {args.output}')


if __name__ == '__main__':
    main()
