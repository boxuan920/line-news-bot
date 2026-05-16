import os
from flask import Flask, request, abort
from google import genai  # 最新版 SDK
from google.genai import types

from linebot.v3.webhook import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.webhooks import MessageEvent, TextMessageContent
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi, ReplyMessageRequest, TextMessage
)

app = Flask(__name__)

# --- 這裡請填入你的資訊 ---
CHANNEL_ACCESS_TOKEN = "anSsqRXFYMnfe1bPZflfI5NCiGrC+e3N4M9vLv3TJXzIO31Krawa3yesQrG6y0xTBNTd4H6t06eW2NJXBsdx5G OYv6/NUgCdX5gqxegBHTYbTWwpdcIolzRcYWy/qCUQN9anBxwgd2CVwnGLxYFKJwdB04t89/1O/w1cDnyilFU="
CHANNEL_SECRET = "eabb391d797148b2e67d0cdff4648fe5"
GEMINI_API_KEY = "AIzaSyBMEIGdnSlzbjhD3qjAg-EAHgzdh3_fj6c" # <--- 這裡記得換掉

# 初始化 Gemini Client
client = genai.Client(api_key=GEMINI_API_KEY)

# 英文教學指令
instruction = (
    "你是一位專業的英文新聞助理。請搜尋當天最新的全球大事（如 BBC/Reuters），"
    "撰寫一段約 150 字的英文文章，並附上 3 個關鍵單字解析、新聞來源網址、及中文摘要。"
)

configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

@app.route("/callback", methods=["POST"])
def callback():
    signature = request.headers["X-Line-Signature"]
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return "OK"

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    # 1. 先給 reply_text 一個預設值，防止 UnboundLocalError
    reply_text = "你好！我是你的英文學習助理。輸入「新聞」或「英文」我就會為你準備今日文章！"
    
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        user_text = event.message.text.lower() # 轉小寫增加判斷準確度

        if "新聞" in user_text or "英文" in user_text:
            try:
                # 確保使用 1.5-flash 避開 429 錯誤
                response = client.models.generate_content(
                    model="models/gemini-1.5-flash",
                    config=types.GenerateContentConfig(
                        system_instruction=instruction,
                        tools=[types.Tool(google_search=types.GoogleSearch())]
                    ),
                    contents="請搜尋今天全球最重要的新聞並寫成英文學習文章。"
                )
                # 2. 只有成功生成時才覆蓋 reply_text
                if response.text:
                    reply_text = response.text
                else:
                    reply_text = "AI 暫時沒有回傳內容，請稍後再試。"
                    
            except Exception as e:
                # 3. 發生錯誤時的處理
                if "429" in str(e):
                    reply_text = "系統忙碌中（額度限制），請等一分鐘後再試一次。"
                else:
                    reply_text = f"抱歉，處理時發生錯誤：{str(e)[:50]}"

        # 最後發送訊息（這時 reply_text 一定會有值）
        line_bot_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply_text)]
            )
        )

if __name__ == "__main__":
    app.run(port=5000)