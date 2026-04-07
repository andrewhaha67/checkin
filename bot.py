import json
import os
import logging
import threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from datetime import datetime, time
import pytz

# --- Flask 心跳网页 (防止 Render 掉线) ---
server = Flask(__name__)
@server.route('/')
def ping():
    return "Robot is alive!", 200

def run_flask():
    # Render 会分配一个 PORT 环境变量
    port = int(os.environ.get("PORT", 8080))
    server.run(host='0.0.0.0', port=port)

# --- 机器人配置 ---
TOKEN = '8799737955:AAGUvCJxIdZh9PkykeF1xB62CZCSVfd1TMc'
GROUP_ID = -1003736659191
MY_TZ = pytz.timezone('Asia/Kuala_Lumpur')
STAFF_FILE = 'staff_list.json'
CHECKIN_FILE = 'daily_checkin.json'
EXCLUDE_LIST = ['wayne gan', 'bs', '永鑫_安德鲁', 'card team']

# --- 数据处理逻辑 (同之前) ---
def load_data(file, is_set=False):
    if os.path.exists(file):
        with open(file, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
                return set(data) if is_set else data
            except: return set() if is_set else {}
    return set() if is_set else {}

def save_data(file, data):
    with open(file, 'w', encoding='utf-8') as f:
        json.dump(list(data) if isinstance(data, set) else data, f, ensure_ascii=False)

staff_list = load_data(STAFF_FILE)
checked_in_today = load_data(CHECKIN_FILE, is_set=True)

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
        if user_id not in staff_list:
            staff_list[user_id] = display_name
            save_data(STAFF_FILE, staff_list)
        if now <= deadline and user_id not in checked_in_today:
            checked_in_today.add(user_id)
            save_data(CHECKIN_FILE, checked_in_today)
            await update.message.reply_text(f"✅ {staff_list[user_id]}，打卡成功！")

async def daily_summary(context: ContextTypes.DEFAULT_TYPE):
    global checked_in_today
    today_str = datetime.now(MY_TZ).strftime('%Y-%m-%d')
    staff_ids = set(staff_list.keys())
    missing_ids = staff_ids - checked_in_today
    missing_names = [f"• {staff_list[uid]}" for uid in missing_ids]
    
    total, present = len(staff_ids), len(checked_in_today)
    if total == 0:
        report = f"📢 {today_str} 提醒：目前名单为空。"
    elif not missing_names:
        report = f"🎉 {today_str} 总结：全员准时打卡！\n应到：{total} | 实到：{present}"
    else:
        report = (f"⏰ {today_str} 考勤总结\n━━━━━━━━━━━━\n📊 统计：应到 {total}，实到 {present}\n\n"
                  f"❌ 【未打卡】：\n" + "\n".join(missing_names) + "\n━━━━━━━━━━━━")
    
    await context.bot.send_message(chat_id=GROUP_ID, text=report)
    checked_in_today = set()
    if os.path.exists(CHECKIN_FILE): os.remove(CHECKIN_FILE)

# --- 启动逻辑 ---
def main():
    # 启动 Flask 线程
    threading.Thread(target=run_flask, daemon=True).start()
    
    # 启动机器人
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.job_queue.run_daily(daily_summary, time=time(hour=10, minute=0, tzinfo=MY_TZ))
    
    print("🚀 云端机器人已启动！")
    app.run_polling()

if __name__ == '__main__':
    main()