import subprocess
import json
import time
import os

ZENFORCE_TOKEN = os.environ["ZENFORCE_TOKEN"]
HIKITORI_TOKEN = os.environ["HIKITORI_TOKEN"]
DISCORD_WEBHOOK = os.environ["DISCORD_WEBHOOK"]


def slack_get(token, method, params=""):
    url = f"https://slack.com/api/{method}?{params}"
    r = subprocess.run(
        ["curl", "-s", "-H", f"Authorization: Bearer {token}", url],
        capture_output=True, text=True
    )
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"ok": False, "error": "parse_error"}


def check_workspace(ws_name, token):
    auth = slack_get(token, "auth.test")
    if not auth.get("ok"):
        return f"認証エラー: {auth.get('error')}"

    user_id = auth["user_id"]
    since = int(time.time()) - 48 * 3600
    missed = []

    cursor = ""
    channels = []
    for _ in range(5):
        params = f"types=public_channel&exclude_archived=true&limit=200"
        if cursor:
            params += f"&cursor={cursor}"
        resp = slack_get(token, "conversations.list", params)
        if not resp.get("ok"):
            break
        for ch in resp.get("channels", []):
            if ch.get("is_member"):
                channels.append(ch)
        cursor = resp.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break

    for ch in channels:
        ch_id = ch["id"]
        ch_name = ch.get("name", ch_id)
        hist = slack_get(token, "conversations.history",
                         f"channel={ch_id}&oldest={since}&limit=100")
        if not hist.get("ok"):
            continue

        for msg in hist.get("messages", []):
            if msg.get("subtype") or msg.get("bot_id"):
                continue
            msg_user = msg.get("user", "")
            text = msg.get("text", "")
            ts = msg.get("ts", "0")
            dt = time.strftime("%m/%d %H:%M", time.localtime(float(ts)))

            if f"<@{user_id}>" in text and msg_user != user_id:
                replied = False
                if msg.get("reply_count", 0) > 0:
                    rep = slack_get(token, "conversations.replies",
                                    f"channel={ch_id}&ts={ts}&limit=50")
                    for rv in rep.get("messages", []):
                        if rv.get("user") == user_id and rv["ts"] != ts:
                            replied = True
                            break
                if not replied:
                    missed.append(f"\u2022 #{ch_name} \u30e1\u30f3\u30b7\u30e7\u30f3 [{dt}] {text[:50]}")

            elif msg_user == user_id and msg.get("reply_count", 0) > 0:
                rep = slack_get(token, "conversations.replies",
                                f"channel={ch_id}&ts={ts}&limit=50")
                msgs_r = rep.get("messages", [])
                if msgs_r and msgs_r[-1].get("user") != user_id:
                    last_u = msgs_r[-1].get("user", "?")
                    missed.append(
                        f"\u2022 #{ch_name} \u30b9\u30ec\u672a\u8fd4\u4fe1 [{dt}] <@{last_u}>\u304b\u3089\u8fd4\u4fe1\u3042\u308a"
                    )

    note = "\u203b\u30d7\u30e9\u30a4\u30d9\u30fc\u30c8ch/DM\u306f\u30c8\u30fc\u30af\u30f3\u6a29\u9650\u5916"
    if missed:
        return "\n".join(missed) + f"\n\n_{note}_"
    else:
        return f"\u2705 \u8fd4\u4fe1\u6f0f\u308c\u306a\u3057\n\n_{note}_"


def main():
    print("zenforce チェック中...")
    z = check_workspace("zenforce", ZENFORCE_TOKEN)
    print("hikitori チェック中...")
    h = check_workspace("hikitori", HIKITORI_TOKEN)

    payload = {
        "content": "\U0001f50d **Slack\u8fd4\u4fe1\u6f0f\u308c\u30d1\u30c8\u30ed\u30fc\u30eb** - \u6bce\u65e518:00 JST",
        "embeds": [
            {"title": "\U0001f4cc zenforce", "description": z, "color": 15158332},
            {"title": "\U0001f4cc hikitori", "description": h, "color": 3447003}
        ]
    }

    r = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
         "-X", "POST", DISCORD_WEBHOOK,
         "-H", "Content-Type: application/json",
         "-d", json.dumps(payload, ensure_ascii=False)],
        capture_output=True, text=True
    )
    print(f"Discord HTTP: {r.stdout}")


if __name__ == "__main__":
    main()
