import time
import json
import random
import sys
import os
from datetime import datetime
import requests
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore

# === 配置区域 ===
# 1. 密钥文件名 (保持这个名字，不要改)
SERVICE_ACCOUNT_KEY = "serviceAccountKey.json"

# 2. 你的 App ID
APP_ID = "omnimonitor-40571" 

DATA_COLLECTION_PATH = f"artifacts/{APP_ID}/public/data/news_feed"
LOG_COLLECTION_PATH = f"artifacts/{APP_ID}/public/data/system_logs"

# === 初始化 Firebase ===
if not firebase_admin._apps:
    try:
        # 检查密钥文件是否存在
        if not os.path.exists(SERVICE_ACCOUNT_KEY):
            print(f"❌ 错误: 找不到 {SERVICE_ACCOUNT_KEY}")
            print("请确保将下载的 JSON 密钥文件放在同级目录下。")
            sys.exit(1)
            
        cred = credentials.Certificate(SERVICE_ACCOUNT_KEY)
        firebase_admin.initialize_app(cred)
        print("✅ Firebase 连接成功")
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        sys.exit(1)

db = firestore.client()

class Logger:
    @staticmethod
    def log(level, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] [{level}] {message}")
        try:
            # 将日志推送到云端
            db.collection(LOG_COLLECTION_PATH).add({
                'level': level,
                'message': message,
                'timestamp': firestore.SERVER_TIMESTAMP
            })
        except Exception as e:
            print(f"日志上传失败: {e}")

class NewsScraper:
    def __init__(self):
        self.sources = [
            {'name': 'CryptoPanic', 'category': 'crypto'},
            {'name': 'Bloomberg', 'category': 'finance'},
            {'name': 'Twitter/X', 'category': 'social'}
        ]

    def fetch_real_data(self):
        """
        真实数据抓取逻辑
        """
        Logger.log("INFO", "正在抓取网络数据...")
        
        try:
            # === 绝对纯净的 URL，不带任何 markdown 格式 ===
            url = "https://min-api.cryptocompare.com/data/v2/news/?lang=EN"
            res = requests.get(url, timeout=10)
            if res.status_code == 200:
                data = res.json().get('Data', [])[:3] # 只取前3条
                return [
                    {
                        'title': item['title'],
                        'source': item['source'],
                        'category': 'crypto',
                        'url': item['url'],
                        'sentiment': 'neutral', 
                        'raw_content': item['body']
                    }
                    for item in data
                ]
        except Exception as e:
            Logger.log("WARN", f"API 请求失败: {e}")
        
        # 如果抓取失败，返回模拟数据保底
        return [self.fetch_mock_data()]

    def fetch_mock_data(self):
        titles = [
            "Bitcoin breaks resistance at $98k",
            "Fed holds rates steady, market rallies",
            "New AI regulation act passed in EU"
        ]
        return {
            'title': random.choice(titles),
            'source': 'System Mock',
            'category': random.choice(['crypto', 'finance']),
            # === 绝对纯净的 URL ===
            'url': "https://google.com",
            'raw_content': 'Mock content...'
        }

    def analyze_and_push(self, items):
        if not isinstance(items, list):
            items = [items]
            
        for item in items:
            # TODO: 这里可以接入 DeepSeek/OpenAI API 进行摘要
            item['summary'] = f"AI Summary: {item['title']} (Automated)"
            item['timestamp'] = firestore.SERVER_TIMESTAMP
            
            try:
                db.collection(DATA_COLLECTION_PATH).add(item)
                Logger.log("SUCCESS", f"已推送: {item['title'][:20]}...")
            except Exception as e:
                Logger.log("ERROR", f"写入数据库失败: {e}")

    def run(self, single_run=False):
        mode_str = 'GitHub Actions (单次)' if single_run else '本地 (循环)'
        Logger.log("INFO", f"系统启动 | 模式: {mode_str}")
        
        if single_run:
            # === GitHub 模式: 跑一次就退 ===
            data = self.fetch_real_data()
            self.analyze_and_push(data)
            Logger.log("INFO", "任务完成，正在退出...")
            return

        # === 本地模式: 无限循环 ===
        while True:
            try:
                data = self.fetch_real_data()
                self.analyze_and_push(data)
                
                Logger.log("INFO", "进入休眠 (60秒)...")
                time.sleep(60) 
            except KeyboardInterrupt:
                Logger.log("WARN", "用户手动停止")
                break
            except Exception as e:
                Logger.log("ERROR", f"主循环出错: {e}")
                time.sleep(10)

if __name__ == "__main__":
    # 检查命令行参数
    is_single_run = len(sys.argv) > 1 and sys.argv[1] == 'once'
    bot = NewsScraper()
    bot.run(single_run=is_single_run)