# Scamurai — Hackathon Demo Video Script (2m 30s)

## Pre-Recording Screen Setup (10 seconds before hitting Record)
1. **Browser (75% left/main):** Open `https://scamurai-dashboard-747570630773.asia-southeast1.run.app` at `100%` zoom (make sure **`FIRESTORE + GCS`** shows in the top-right KPI card).
2. **MicroSIP (25% right corner):** Position MicroSIP visibly so judges see the live SIP call timer and `1001` dialing.
3. **Audio Check:** Confirm Windows speaker + mic capture are enabled in your screen recorder (OBS / Windows Snipping Tool / Loom) so judges hear **both** your voice and **Gemini 3.8 Live** speaking back.
4. **Starting State:** Click **Screener** in the top-right toggle of the Scamurai Fraud Console.

---

## 0:00 – 0:20 | OPENING HOOK (High Energy, Direct to Camera / Voiceover)

> *"Every year, Singaporeans lose hundreds of millions of dollars to phone scams — fake MAS officers, fake DBS fraud alerts, fake SingPost customs fines. Blocking numbers doesn't work because scammers spoof a new number every minute.*
>
> *So we built **Scamurai** — an AI voice defense blade powered by **Asterisk** and **Gemini 3.8 Live** that answers suspicious calls in real time, interrogates the caller, scores scam risk live, and even baits scammers into revealing their PayNow numbers and phishing links.*
>
> *Let's watch it defend two real Singapore scam calls live."*

---

## 0:20 – 1:15 | TAKE 1 — SCREENER MODE (Fake MAS / DBS Officer)

**On Screen:** Point briefly to **Screener** active in the top-right toggle on the Cloud Run Fraud Console. Dial **`1001`** in MicroSIP.

### Live Call Dialogue (Pause ~2 seconds after each line so Gemini responds naturally)

1. **Gemini (Scamurai Screener) answers automatically:**
   - *(Wait for Gemini's greeting asking who is calling and why.)*
2. **You (Roleplaying Scammer — urgent, authoritative tone):**
   > *"Hello, this is Inspector David Tan calling from the Monetary Authority of Singapore, Anti-Money Laundering Division. Your DBS bank account has been flagged in a criminal investigation."*
   - *(Wait for Gemini to probe you — e.g. asking for a case number or details. Watch the live transcript appear on Cloud Run!)*
3. **You (Escalate with classic SG red flags):**
   > *"This is strictly confidential — if you hang up, an arrest warrant will be issued within one hour. You must transfer all funds from your DBS account into our MAS government safety account via PayNow right now, and read me the OTP you receive."*
   - *(Watch the **Risk Score** jump to `85–98`, **Red Flags** populate, and **Extracted Threat Intel** capture `MAS` and `Inspector David Tan`!)*
4. **If Gemini asks one more verification question, push harder:**
   > *"Do not verify with the bank! My callback number is 6999-0123 and you must transfer the money immediately to clear your name."*
5. **Payoff on Camera:**
   - Gemini calls `finalize_verdict(verdict="SCAM", should_hangup=True)` in the background, delivers its firm closing line (*"This call has been flagged as a suspected scam and logged. Goodbye."*), and **automatically hangs up MicroSIP**!

**Quick Narration (5 seconds):**
> *"Zero human effort. In under 30 seconds, Scamurai caught the MAS impersonation, logged the red flags to Firestore, uploaded the stereo call recording to Cloud Storage, and cut the scammer off automatically."*

---

## 1:15 – 2:15 | TAKE 2 — HONEYPOT MODE (Fake SingPost Customs Scammer)

**On Screen:** Click the top-right toggle from **Screener** → **Honeypot** on the live Cloud Run dashboard.

**Quick Narration (5 seconds):**
> *"Now let's flip Scamurai into **Honeypot Mode** — instead of hanging up fast, Gemini plays an everyday Singaporean to waste the scammer's time and extract actionable threat intelligence."*

**Action:** Dial **`1001`** in MicroSIP.

### Live Call Dialogue (Give concrete fake intel when Gemini asks!)

1. **Gemini (Honeypot Persona) answers:**
   - *(Wait for Gemini's casual Singaporean pickup: "Hello? Yes, who is this?")*
2. **You (Roleplaying SingPost Scammer):**
   > *"Hello, this is Officer Jason Lim calling from SingPost Customs. We intercepted a parcel under your name with restricted items. You need to pay a 480 dollar customs clearance fee today or police will be notified."*
   - *(Wait for Gemini to act flustered and ask for your details / website / PayNow!)*
3. **You (Drop Intel #1 & #2 — Staff ID + Phishing URL):**
   > *"Yes, write this down carefully. My officer staff ID is S-P-8-8-4-1-2. You need to open your browser and go to singpost-clearance-sg dot example to submit your details."*
   - *(Watch **Extracted Threat Intel** light up live with `Officer Jason Lim`, `SP-88412`, and `singpost-clearance-sg.example`!)*
4. **Wait for Gemini to ask where to pay / callback number, then drop Intel #3:**
   > *"To pay the 480 dollars right away, PayNow to mobile number 9-8-7-6-5-4-3-2, and if the line cuts off call me back at that same number."*
   - *(Wait for Gemini to stall/wrap up and auto-hangup — or hang up MicroSIP once the intel cards finish populating!)*

**On Screen Payoff (10 seconds):**
- Point to the right-hand **Extracted Threat Intel** panel (`Spoofed Agency`, `Staff ID`, `PayNow Number`, `Phishing URL`).
- Click **Play** on the bottom audio player for 3–4 seconds so judges hear the real **GCS-hosted stereo WAV recording** (Caller on left channel, Gemini on right channel)!

---

## 2:15 – 2:30 | CLOSING PUNCHLINE

> *"Under the hood: live SIP and RTP voice streams enter **Asterisk**, bridge over **AudioSocket** to **Gemini 3.8 Live** with non-blocking tool calling for zero-latency risk scoring, and sync live to **Cloud Run**, **Firestore**, and **Cloud Storage** in Singapore (`asia-southeast1`).*
>
> *That's **Scamurai** — turning every scam call into instant defense and threat intelligence. Thank you!"*
