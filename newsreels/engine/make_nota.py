"""NOTA Reel (Hinglish, Indian Hindi voice): reuses the shrinkflation collage engine."""
import sys
from pathlib import Path

import art_nota
import make_video

# Hindi (Devanagari) text the voice reads | Roman Hinglish caption | stamp | effect | red box (art coords) | red stamp?
LINES = [
    ("2024 में इंदौर के दो लाख से ज़्यादा लोगों ने नोटा दबाया।", "2024 mein Indore ke 2 lakh+ logon ne NOTA dabaya.",
     "2 LAKH+ NOTA", "hit", (600, 140, 850, 340), True),
    ("क्या इससे कुछ बदला?", "Kya isse kuch badla?", "KUCH BADLA?", "zoom", None, False),
    ("नोटा, यानी इनमें से कोई नहीं।", "NOTA, yaani inmein se koi nahi.", "NONE OF THE ABOVE", "slide", None, True),
    ("दो हज़ार तेरह में, सुप्रीम कोर्ट के फ़ैसले के बाद ये बटन आया।",
     "2013 mein, Supreme Court ke faisle ke baad ye button aaya.", "SUPREME COURT · 2013", "slide",
     (30, 280, 700, 420), True),
    ("ताकि आप चुपचाप, सारे उम्मीदवारों को रिजेक्ट कर सकें।", "Taaki aap chupchaap, saare candidates ko reject kar sakein.",
     "SECRET REJECTION", "zoom", None, False),
    ("सबूत ए: इंदौर में नोटा दूसरे नंबर पर रहा, ये एक रिकॉर्ड था।", "Proof A: Indore mein NOTA doosre number par raha. Record!",
     "PROOF A · ECI RESULTS", "slide", (30, 280, 700, 400), True),
    ("लेकिन जीतने वाला, फिर भी लाखों वोटों से जीता।", "Lekin jeetne wala, phir bhi laakhon voton se jeeta.",
     "WINNER STILL WON", "hit", (40, 170, 830, 290), True),
    ("सबूत बी: चुनाव आयोग के नियम साफ़ हैं।", "Proof B: Election Commission ke rules saaf hain.",
     "PROOF B · ECI RULES", "slide", None, False),
    ("नोटा के वोट गिने जाते हैं, पर जिसे सबसे ज़्यादा वोट मिले, वही जीतता है।",
     "NOTA ke vote gine jaate hain, par jise sabse zyada vote mile, wahi jeetta hai.", "MOST VOTES WINS", "zoom",
     None, True),
    ("चाहे नोटा सबसे आगे ही क्यों न हो।", "Chahe NOTA sabse aage hi kyon na ho.", "EVEN IF NOTA TOPS", "hit",
     (110, 60, 360, 640), True),
    ("फ़ैसला: नोटा विरोध की आवाज़ है, वीटो नहीं।", "Faisla: NOTA virodh ki awaaz hai, veto nahi.",
     "VERDICT: PROTEST, NOT VETO", "hit", None, True),
    ("असली बदलाव चाहिए, तो पार्टियों से बेहतर उम्मीदवार माँगिए।", "Asli badlaav chahiye, toh parties se behtar candidates maangiye.",
     "DEMAND BETTER CANDIDATES", "zoombox", (60, 150, 820, 660), True),
]
SOURCES = ["SOURCE: ECI results 2024", "", "", "SOURCE: Supreme Court, PUCL v. UoI (2013)", "",
           "SOURCE: ECI results, Indore 2024", "SOURCE: ECI results, Indore 2024", "SOURCE: ECI rules on NOTA",
           "SOURCE: ECI rules on NOTA", "HYPOTHETICAL · SOURCE: ECI rules", "SOURCES: Supreme Court · ECI", ""]

if __name__ == "__main__":
    make_video.main(Path(sys.argv[1]), dict(
        beats=[(cap, st, fx, box, red) for _, cap, st, fx, box, red in LINES],
        tts=[hi for hi, *_ in LINES], captions=[cap for _, cap, *_ in LINES], sources=SOURCES,
        cards=art_nota.cards, voice=sys.argv[2] if len(sys.argv) > 2 else "hm_omega", lang="hi",
        name="nota_reel_45s.mp4", length=45, speed=1.12))
