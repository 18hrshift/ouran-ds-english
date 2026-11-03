"""Translate fixed ARM9 menu greetings without relocating code or strings."""
from pathlib import Path

# Exact original strings and addresses from the local ARM9. English must fit
# inside the original allocation, including its existing NUL terminator.
GREETINGS = (
    (0xF24F4, "今日はどうする？", "What's the plan?"),
    (0xF2684, "……今日はどうする？", "...What shall we do?"),
    (0xF269C, "お待ちしておりました", "We've awaited you."),
    (0xF2714, "今日は、どうしようか？", "What should we do?"),
    (0xF2744, "……ようこそ、ホスト部へ", "...Welcome to our club."),
    (0xF27B4, "ハーイ、いらっしゃいませー", "Hi there! Welcome!"),
    (0xF27D0, "ハーイ、いらっしゃいませー", "Hi there! Welcome!"),
    (0xF293C, "ようこそ、我が桜蘭ホスト部へ", "Welcome to Ouran Host Club!"),
    (0xF295C, "本日は、いかがいたしますか？", "How may I help you today?"),
    (0xF297C, "いらっしゃーい♪　ケーキ食べる？", "Welcome! Want some cake?"),
    (0xF2A0C, "本日のメニューは、\nいかがいたしましょう？", "What would you like\non today's menu?"),
    (0xF2A9C, "ねえねえ、今日はどうするの？\nあ、そうだ、ミルク飲む？", "Hey, what shall we do today?\nOh, want some milk?"),
)


def patch_greetings(path: Path) -> list[dict]:
    data = bytearray(path.read_bytes())
    records = []
    for offset, japanese, english in GREETINGS:
        original = japanese.encode("shift_jis") + b"\0"
        translated = english.encode("ascii") + b"\0"
        if len(translated) > len(original):
            raise ValueError(f"greeting too long at {offset:#x}")
        replacement = translated.ljust(len(original), b"\0")
        if data[offset:offset + len(original)] not in (original, replacement):
            raise ValueError(f"unexpected ARM9 greeting at {offset:#x}")
        data[offset:offset + len(original)] = replacement
        records.append({"offset": hex(offset), "english": english,
                        "size": len(original)})
    path.write_bytes(data)
    return records
