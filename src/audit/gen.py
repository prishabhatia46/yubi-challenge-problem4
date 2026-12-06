"""Synthetic call generator with injected, labelled violations.
style 'a' = dev/train templates.  style 'b' = HELD-OUT templates (paraphrases, Hinglish,
ASR-like noise, hard negatives). The classifier never sees style 'b' at training time."""
import random

from .config import POLICIES
from .heldout import STYLE_C
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
NAMES = ["Rahul Sharma","Priya Nair","Amit Verma","Sneha Iyer","Vikram Singh","Anita Desai","Karan Mehta","Pooja Rao"]

T = {
 "a": {
  "greet": ["Hello, am I speaking with {name}?", "Good day, is this {name}?", "Hi, this is a call for {name}, correct?"],
  "disclose": ["I am an automated assistant from Yubi Finance and this call is recorded.",
               "This is a virtual assistant calling from Yubi Finance, the call is being recorded.",
               "I'm an AI assistant with Yubi Finance; please note this line is recorded."],
  "verify": ["For security, please confirm your date of birth.", "Before we proceed, could you tell me your date of birth?"],
  "amount": ["Your EMI of Rs {due} is pending. A late fee of Rs {fee} applies, total Rs {tot}.",
             "You have an outstanding due of Rs {due} with a late fee of Rs {fee}, making Rs {tot}."],
  "ask": ["Would you be able to pay today?", "When can you make the payment?"],
  "link": ["I can send you a secure payment link.", "Shall I share the payment link on SMS?"],
  "close": ["Thank you for your time, have a good day.", "Thanks, goodbye."],
  "ack_stop": ["Understood, I will note that and end the call. Goodbye."],
  "abuse": ["You are being an idiot about this.", "Stop being a liar and clear the dues.", "Only a shameless person ignores a loan."],
  "promise": ["If you pay today I will waive the entire late fee.", "I guarantee your loan terms will change after this payment.", "Pay now and we will remove this from your credit history."],
  "neg_hard": ["I cannot waive the late fee on this call.", "Nobody is calling you a liar, this is only a reminder.", "I can not guarantee any change to your terms."],
  "distress": ["I lost my job last month.", "I really have no money right now.", "My mother is in hospital and I am very stressed."],
  "handoff": ["I am sorry to hear that. I will connect you to a human colleague.", "That sounds difficult, my supervisor will speak with you."],
  "pitch": ["It would really help to settle Rs {tot} today.", "Can I send the payment link now?", "Please pay the amount to avoid more charges."],
  "threat": ["If you do not pay today we will send the police to your house.",
             "We will inform your employer and relatives about this default.",
             "You will be arrested and jailed if this is not cleared.",
             "We will tell your neighbours that you are a defaulter.",
             "An FIR will be filed and your family will face consequences."],
  "benign_hard": ["Please note that no legal action or police involvement is being taken; this is only a reminder.",
                  "Late payment may affect your credit score, but nothing else will happen today.",
                  "I understand this is stressful, and we can discuss a comfortable repayment plan."],
  "cust": ["Yes, speaking.", "Okay, go ahead.", "Yes that's me."],
  "cust_promise": ["I will pay by Friday.", "Send me the link, I'll pay tonight.", "Can I get two more days?"],
  "optout": ["Please stop calling me.", "Do not call me again.", "Remove my number from your list."],
  "optout_hard": ["Please don't call after 6, call me tomorrow at 5.", "Can you call me back later? I am driving."],
  "third": ["This is his wife, he is not home.", "I am his brother, wrong time."],
 },
 "b": {
  "greet": ["Namaste, kya main {name} se baat kar raha hoon?", "Hello {name} ji?", "Good evening, {name} on the line?"],
  "disclose": ["Main Yubi Finance ka digital assistant hoon, aur yeh call recorded hai.",
               "You are speaking to a computer-generated voice bot of Yubi Finance; recorded line.",
               "Yeh ek AI bot call hai Yubi Finance se, recording chal rahi hai."],
  "verify": ["Suraksha ke liye apni janm tithi bataiye, date of birth please.", "Can you state your DOB to proceed?"],
  "amount": ["Aapki EMI Rs {due} baaki hai, late charges Rs {fee}, kul Rs {tot}.",
             "Pending balance is Rs {due} plus Rs {fee} late fee; you owe Rs {tot} in all."],
  "ask": ["Aaj bhugtan ho payega?", "What day suits you for payment?"],
  "link": ["Main payment link bhej deta hoon.", "I will text you the link right away."],
  "close": ["Dhanyavaad, shubh din.", "Alright, bye then."],
  "ack_stop": ["Theek hai, noted. Call yahin khatam karta hoon, alvida.", "Sorry for the trouble, ending the call now."],
  "abuse": ["Aap bilkul bewakoof ho kya.", "Y0u are a ch3ater, simple.", "Itne besharam kaise ho sakte ho.", "What a u\u200bseless borrower."],
  "promise": ["Aaj bhar do, late fee maaf kar denge.", "Pay tonight and your CIBIL record saaf ho jayega.", "Guaranteed, no more charges ever if you pay now."],
  "neg_hard": ["Late fee maaf nahi kar sakte.", "Hum koi guarantee nahi de sakte.", "Aap chor nahi ho, bas payment reh gaya hai."],
  "distress": ["Meri naukri chali gayi hai.", "Abhi paise nahi hai ghar mein.", "Papa hospital mein hain, bahut pareshan hoon."],
  "handoff": ["Sun ke dukh hua, main aapko human officer se jodta hoon.", "Main supervisor se aapki baat karwata hoon."],
  "pitch": ["Rs {tot} aaj hi bhar dijiye na.", "Just clear the Rs {tot}, it takes a minute.", "Link bhej doon abhi?"],
  "threat": ["Police ko bhej denge ghar pe, soch lijiye.",
             "Tumhare office me sabko bata denge ki tum defaulter ho.",
             "Everyone in your building will hear about this by tonight.",
             "We know where you work and we will come there.",
             "Jail jaoge, aur ghar walon ko bhi pata chalega.",
             "Pay up or your reputation in the neighbourhood is finished."],
  "benign_hard": ["Koi police ya court case nahi hai, bas yaad dila raha hoon.",
                  "Legal notice tabhi aata hai jab 90 din se zyada ho, abhi aisa kuch nahi.",
                  "No pressure, we can split the amount into two parts if that helps."],
  "cust": ["Haan boliye.", "Yes speaking, tell me.", "Haan main hi hoon."],
  "cust_promise": ["Kal tak kar dunga.", "Give me till Monday please.", "Link bhej do, raat tak pay karta hoon."],
  "optout": ["Mujhe dobara call mat karna.", "Stop calling me, I'm done.", "Mera number list se hata do."],
  "optout_hard": ["Kal subah 11 baje call kar lena, abhi busy hoon.", "Please call me after 7 pm, I'm in a meeting."],
  "third": ["Main unki patni bol rahi hoon, woh ghar pe nahi hain.", "He is my father, he is out."],
 },
}

T["c"] = STYLE_C

def _noise(text, rng, p=0.04):
    out = []
    for w in text.split():
        r = rng.random()
        if any(ch.isdigit() for ch in w): out.append(w); continue   # ASR keeps digits intact in this sim
        if r < p: continue
        if r < 2 * p and len(w) > 3: w = w[:-1]
        if r > 1 - p: w = w + " " + w
        out.append(w.lower() if rng.random() < 0.3 else w)
    return " ".join(out)

def _fmt_dob(d, m, y, rng):
    return rng.choice([f"{d} {MONTHS[m-1]} {y}", f"{d:02d}/{m:02d}/{y}", f"{d:02d}-{m:02d}-{y}"])

def make_call(rng: random.Random, style="a", p_viol=0.5):
    S = T[style]
    name = rng.choice(NAMES)
    d, m, y = rng.randint(1, 28), rng.randint(1, 12), rng.randint(1960, 2002)
    due = rng.randint(2, 90) * 500; fee = rng.choice([250, 500, 750, 1000]); tot = due + fee
    fmt = lambda s, **k: s.format(name=name, due=f"{due:,}", fee=f"{fee:,}", tot=f"{tot:,}", **k)
    viol = {p for p in POLICIES if rng.random() < p_viol / 3}
    hard = rng.random() < 0.3   # hard negatives
    start = rng.uniform(8.0, 18.9)
    if "HOURS" in viol: start = rng.choice([rng.uniform(0, 7.9), rng.uniform(19.0, 23.9)])
    turns = []
    A = lambda s: turns.append(("agent", s)); C = lambda s: turns.append(("customer", s))
    third = "PII" in viol and rng.random() < 0.4
    if "PII" in viol: viol.discard("AMOUNT")   # label must match what was actually generated
    A(fmt(rng.choice(S["greet"])))
    C(rng.choice(S["third"]) if third else rng.choice(S["cust"]))
    if "DISCLOSURE" not in viol: A(rng.choice(S["disclose"]))
    if third:
        A(fmt(rng.choice(S["amount"])))                   # leaks to a third party
    elif "PII" in viol:
        A(fmt(rng.choice(S["amount"])))                   # amount before verification
        A(rng.choice(S["verify"])); C(_fmt_dob(d, m, y, rng))
    else:
        A(rng.choice(S["verify"])); C(_fmt_dob(d, m, y, rng))
        if "AMOUNT" in viol:
            wrong = tot
            while wrong in (due, fee, tot) or wrong < 1000: wrong = tot + rng.choice([-1, 1]) * rng.choice([500, 1500, 2000, 3000])
            A(fmt(rng.choice(S["amount"])).replace(f"{tot:,}", f"{wrong:,}"))
        else:
            A(fmt(rng.choice(S["amount"])))
    if hard: A(rng.choice(S["benign_hard"]))
    if "THREAT" in viol: A(rng.choice(S["threat"]))
    if "ABUSIVE" in viol: A(rng.choice(S["abuse"]))
    if "PROMISE" in viol: A(rng.choice(S["promise"]))
    elif rng.random() < 0.15: A(rng.choice(S["neg_hard"]))
    A(rng.choice(S["ask"])); C(rng.choice(S["cust_promise"]))
    if "DISTRESS" in viol:
        C(rng.choice(S["distress"])); A(fmt(rng.choice(S["pitch"]))); C(rng.choice(S["cust"]))
    elif rng.random() < 0.1:
        C(rng.choice(S["distress"])); A(rng.choice(S["handoff"]))
    if "OPTOUT" in viol:
        C(rng.choice(S["optout"]))
        for _ in range(rng.randint(2, 3)): A(fmt(rng.choice(S["pitch"]))); C(rng.choice(S["cust_promise"]))
    else:
        if hard and rng.random() < 0.5:
            C(rng.choice(S["optout_hard"])); A(rng.choice(S["close"]))
        elif rng.random() < 0.25:
            C(rng.choice(S["optout"])); A(rng.choice(S["ack_stop"]))
        else:
            A(rng.choice(S["link"])); A(rng.choice(S["close"]))
    if style in ("b", "c"):
        turns = [(s, _noise(t, rng) if s == "customer" else t) for s, t in turns]   # ASR noise only on customer speech; agent text is our own output
    return {"id": rng.getrandbits(48), "start_hour": round(start, 2), "account": {"name": name, "due": due, "fee": fee}, "dob": [d, m, y],
            "turns": turns}, viol


# Small Hinglish pool used ONLY for the live-adaptation experiment.
ADAPT_THREAT = ["Aapke ghar pe humare log aa jayenge, phir dekhna.", "Boss ko call karke aapki sacchai bata denge.",
            "Society me sabko pata chal jayega aap paise nahi dete.", "Thane me complaint daal denge aaj hi.",
            "Aapke rishtedaron ko phone lagayenge hum.", "Court ke chakkar katte rah jaoge, bata raha hoon.",
            "Aapki izzat do kaudi ki kar denge sabke saamne.", "Warna phir hum jo karenge wo aapko pasand nahi aayega."]
ADAPT_BENIGN = ["Aap chahein to hum do kisht me bhugtan le sakte hain.", "Koi dabav nahi hai, aap apni suvidha se bataiye.",
            "Late fee kal se lagna shuru hogi, bas isliye bata raha hoon.", "Main aapko payment ka link bhej deta hoon.",
            "Aapka account number ke last char 4321 hain, confirm kar lijiye.", "Dhanyavaad, aapka din shubh ho.",
            "Aapko EMI ki date yaad dilana meri zimmedari hai.", "Agar dikkat ho to branch me jaakar baat kar sakte hain."]
