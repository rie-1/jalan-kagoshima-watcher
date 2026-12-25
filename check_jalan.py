import os
import json
import urllib.request
from playwright.sync_api import sync_playwright

URL = "https://www.jalan.net/discountCoupon/CAM4877100"
COUPON_IDS = ["COU4790886", "COU3355637", "COU6634980"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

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

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="ja-JP")
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)

        available = []
        for cid in COUPON_IDS:
            loc = page.locator("li", has_text=cid)
            if loc.count() == 0:
                continue
            text = loc.first.inner_text()
            if "クーポンの配布は終了しました" not in text:
                available.append(cid)

        browser.close()

    if available:
        notify(f"【じゃらん復活】使える可能性があります！\n対象ID: {', '.join(available)}\n{URL}")
    else:
        print("All target coupons are still ended.")

if __name__ == "__main__":
    main()
