"""Normalize clock and location phrases without translating customer evidence."""

import re


def dialect(text):
    if re.search("आहे|नाही|जवळ|वाजता|करू नका|उद्या|येऊ|माझ", text):
        return "Marathi"
    if re.search("[ऀ-ॿ]", text):
        return "Hindi"
    if re.search(
        r"\b(baje|paas|nahi|mera|mat|kal|bhai|karna|kitna|wala|raha|aana|ghar|hai)\b",
        text,
        re.IGNORECASE,
    ):
        return "Hinglish"
    return "English"


def normalize(text):
    t = text.lower().translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    t = re.sub(r"(?<![a-z])([ap])\s*\.?(?:\s*)m\.?\b", r"\1m", t)
    for n, words in [
        (9, "नऊ|नौ|nau|nine"),
        (11, "ग्यारह|अकरा|gyarah|eleven"),
        (2, "दो|दोन|do|two"),
        (4, "चार|chaar|char|four"),
    ]:
        t = re.sub(r"(?<!\w)(" + words + r")(?=\s*(?:बजे|वाजता|baje|am|pm))", str(n), t)
    return (
        re.sub("वाजता|वाजून|bajey", "baje", t)
        .replace("p.m.", "pm")
        .replace("a.m.", "am")
    )


def local_fields(text):
    mark = re.search(
        r"(?:^|[,।.;?!])\s*([^,।.;?!]+?)\s*(?:के पास|ke paas|ke pas|च्या जवळ|जवळ|पाशी)",
        text,
        re.IGNORECASE,
    )
    if not mark:
        mark = re.search(
            r"\b(?:near|beside|opposite|at)\s+([^,.;।?!]+)", text, re.IGNORECASE
        )
    landmark = mark[1].strip() if mark else None
    issue = next(
        (
            v.strip()
            for v in re.split("[,.;।?!]", text)
            if re.search(
                r"नाही|खराब|गळत|आवाज|थंड|बंद|nahi|kharab|leak|noise|noisy|not (?:cooling|heating|working|spin)|टपक|नहीं कर|रिस|आवाज़|धूर|burning|जलने",
                v,
                re.IGNORECASE,
            )
        ),
        None,
    )
    return issue, landmark


def policy(text):
    t = text.lower().replace("’", "'")
    stop = bool(
        re.search(
            "do not call|don't call|stop calling|never call|no more calls|फोन मत|कॉल मत|कॉल न करें|call mat|फोन करू नका|कॉल करू नका|फोन नको|mat kar|call nahi",
            t,
        )
    )
    danger = bool(
        re.search(
            "burning|burnt|smoke|spark|fire|electric shock|gas leak|धुआ|जलने|चिंगारी|आग|करंट|जल रहा|jalne|jal raha|जळ|धूर|ठिणग|वास येतो|dhuan",
            t,
        )
    )
    conflict = bool(
        re.search(
            "not be home|not home|won't be|can't be|cannot be|never mind|not available|घर पर नहीं|नहीं रह|cancel|रद्द|घरी नसेन|घरी नाही|ghar par nahi|ghar pe nahi|मत आना|येऊ नका",
            t,
        )
    )
    return stop, danger, conflict
