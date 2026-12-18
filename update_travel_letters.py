from pathlib import Path
import re

from docx import Document


SOURCE = Path(r"C:\Users\ZHTE\Marathonmyanmar Dropbox\Zin Min Htet\Marathon Myanmar\ခရီးသွားလာခွင့်ဆိုင်ရာ ထောက်ခံစာ.docx")
OUTPUT = SOURCE.with_name("ခရီးသွားလာခွင့်ဆိုင်ရာ ထောက်ခံစာ - location updated.docx")

MANDALAY_NAMES = {
    "tun lin kyaw",
    "wai phyo aung",
    "kaung myat kyaw",
    "zin moh moh aung",
    "zune phuu wai",
    "zune phue wai",
}
MANDALAY_DATES = {
    "tun lin kyaw": "(၈)",
    "wai phyo aung": "(၉)",
    "kaung myat kyaw": "(၁၀)",
    "zin moh moh aung": "(၁၀)",
    "zune phuu wai": "(၁၀)",
    "zune phue wai": "(၁၀)",
}
MANDALAY_DESTINATION = "မန္တလေးမြို့၊ မန္တလေးတိုင်းဒေသကြီးအတွင်းသို့"
NAYPYIDAW_DESTINATION = "နေပြည်တော်ကောင်စီနယ်မြေအတွင်းသို့"


def replace_in_paragraph(paragraph, old, new):
    for run in paragraph.runs:
        if old in run.text:
            run.text = run.text.replace(old, new)
            return True
    if old in paragraph.text:
        paragraph.text = paragraph.text.replace(old, new)
        return True
    return False


doc = Document(SOURCE)
updated = []
body_paragraphs = [
    (index, paragraph)
    for index, paragraph in enumerate(doc.paragraphs)
    if "Marathon Myanmar Co., Ltd တွင်" in paragraph.text
]
for index, paragraph in body_paragraphs:
    match = re.search(r"လျက်ရှိသော\s+(.+?)\s+\(ဝန်ထမ်း", paragraph.text)
    if not match:
        raise ValueError(f"Could not identify employee in paragraph: {paragraph.text}")
    name = match.group(1).strip()
    normalized_name = name.casefold()
    destination = MANDALAY_DESTINATION if normalized_name in MANDALAY_NAMES else NAYPYIDAW_DESTINATION
    travel_date = MANDALAY_DATES.get(normalized_name, "(၁၅)")

    date_paragraph = doc.paragraphs[index - 2]
    replace_in_paragraph(
        date_paragraph,
        "၂၀၂၆ ခုနှစ်၊ ဒီဇင်ဘာလ၊ (၈) ရက်။",
        f"၂၀၂၆ ခုနှစ်၊ ဒီဇင်ဘာလ၊ {travel_date} ရက်။",
    )
    replace_in_paragraph(
        paragraph,
        "ခရီးသွားလာရန် လိုအပ်သော စာရွက်စာတမ်းများအတွက်",
        f"{destination} သွားရောက်မည့် ခရီးစဉ်အတွက် လိုအပ်သော စာရွက်စာတမ်းများအတွက်",
    )
    updated.append((name, travel_date, destination))

if len(updated) != 11:
    raise ValueError(f"Expected 11 employee letters, found {len(updated)}")

doc.save(OUTPUT)
print(f"Saved {OUTPUT}")
for row in updated:
    print(" | ".join(row))
