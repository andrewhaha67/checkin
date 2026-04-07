import os
import json
import logging
import threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from datetime import datetime, time
import pytz

# --- Flask 保活服务器 ---
server = Flask(__name__)
@server.route('/')
def ping(): return "NS IRONIMAGE Bot is Running", 200

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    server.run(host='0.0.0.0', port=port)

# --- 核心配置 ---
TOKEN = '8799737955:AAGUvCJxIdZh9PkykeF1xB62CZCSVfd1TMc'
GROUP_ID = -1003736659191
MY_TZ = pytz.timezone('Asia/Kuala_Lumpur')
EXCLUDE_LIST = ['wayne gan', 'bs', '永鑫_安德鲁', 'card team']

# 内存中的打卡记录 (仅当天有效)
checked_in_today = set()

# 自动学习名单 (如果云端重启会重置，建议稍后在 Render 后台设置变量)
staff_list = {}

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    if update.effective_chat.id != GROUP_ID: return
    
    user = update.effective_user
    display_name = user.full_name
    if any(boss.lower() in display_name.lower() for boss in EXCLUDE_LIST): return

    text = update.message.text.lower().strip()
    now = datetime.now(MY_TZ)
    deadline = now.replace(hour=9, minute=30, second=0, microsecond=0)
    keywords = ['早', 'zao', '早上好', 'morning', 'z']

    if any(k == text or text.startswith(k) for k in keywords):
        user_id = str(user.id)
        # 自动学习逻辑
        if user_id not in staff_list:
            staff_list[user_id] = display_name
            print(f"✨ 新录入员工: {display_name}")

        if now <= deadline and user_id not in checked_in_today:
            checked_in_today.add(user_id)
            await update.message.reply_text(f"✅ {display_name}，打卡成功！")

async def daily_summary(context: ContextTypes.DEFAULT_TYPE):
    global checked_in_today
    today_str = datetime.now(MY_TZ).strftime('%Y-%m-%d')
    
    missing_names = [f"• {name}" for uid, name in staff_list.items() if uid not in checked_in_today]
    total, present = len(staff_list), len(checked_in_today)
    
    if total == 0:
        report = f"📢 {today_str} 提醒：名单为空，请员工明早 09:30 前打卡以激活名单。"
    elif not missing_names:
        report = f"🎉 {today_str} 总结：全员准时打卡！\n应到：{total} | 实到：{present}"
    else:
        report = (f"⏰ {today_str} 考勤总结\n━━━━━━━━━━━━\n📊 统计：应到 {total}，实到 {present}\n\n"
                  f"❌ 【未打卡】：\n" + "\n".join(missing_names) + "\n━━━━━━━━━━━━")
    
    await context.bot.send_message(chat_id=GROUP_ID, text=report)
    checked_in_today.clear() # 清空今日记录

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.job_queue.run_daily(daily_summary, time=time(hour=10, minute=0, tzinfo=MY_TZ))
    print("🚀 云端考勤机已启动")
    app.run_polling()

if __name__ == '__main__':
    main()
