import os
import re
import json
import urllib.request
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

URL = "https://www.jalan.net/discountCoupon/CAM4877100"
COUPON_IDS = ["COU4790886", "COU3355637", "COU6634980"]
STATE_FILE = "state.json"

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

JST = timezone(timedelta(hours=9))


def notify(message: str):
    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "disable_web_page_preview": True,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        res.read()


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def extract_remaining(text: str) -> str:
    # ページ上の「残り○枚」「あと○枚」「先着○名」などを拾う
    patterns = [
        r"残り\s*[\d,]+\s*枚",
        r"あと\s*[\d,]+\s*枚",
        r"残\s*[\d,]+\s*枚",
        r"先着\s*[\d,]+\s*枚",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return re.sub(r"\s+", "", m.group(0))
    return "枚数表示なし"


def main():
    prev_state = load_state()
    new_state = dict(prev_state)
    now_str = datetime.now(JST).strftime("%H:%M")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="ja-JP",
            timezone_id="Asia/Tokyo",
            user_agent=USER_AGENT,
        )
        page = context.new_page()
        page.set_default_timeout(60000)

        page.goto(URL, wait_until="domcontentloaded")
        page.wait_for_timeout(8000)

        body_text = page.locator("body").inner_text()
        if not body_text.strip():
            browser.close()
            raise RuntimeError("Page body is empty (possible block or slow load)")

        revived = []
        for cid in COUPON_IDS:
            loc = page.locator("li", has_text=cid)
            if loc.count() == 0:
                continue

            text = loc.first.inner_text()
            if "クーポンの配布は終了しました" in text:
                curr_status = "ended"
                remaining = ""
            else:
                curr_status = "available"
                remaining = extract_remaining(text)

            prev_status = prev_state.get(cid, {}).get("status", "ended")

            # 前回が「終了(ended)」で、今回「復活(available)」した瞬間だけ通知
            if prev_status != "available" and curr_status == "available":
                revived.append(f"・{cid}：{remaining}")

            new_state[cid] = {
                "status": curr_status,
                "remaining": remaining,
                "updated_at": now_str,
            }

        browser.close()

    save_state(new_state)

    if revived:
        lines = "\n".join(revived)
        notify(
            f"【じゃらん復活】（{now_str}現在）\n"
            f"{lines}\n"
            f"{URL}"
        )
    else:
        print(f"[{now_str}] No new revivals.")


if __name__ == "__main__":
    main()
