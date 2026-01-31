# 圖床服務 - 20260207-marry.me

一個簡單的圖片上傳與短網址服務。

## 本地開發

```bash
pip install -r requirements.txt
python app.py
```

## 部署到 Render

1. 將此專案推送到 GitHub
2. 在 Render.com 建立新的 Web Service
3. 連結 GitHub repo
4. 設定：
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
5. 加入自訂網域 `image.20260207-marry.me`

## 注意事項

⚠️ Render 免費方案的磁碟是**臨時的**（ephemeral），服務重啟後上傳的圖片會消失。

如需永久儲存，建議整合：
- Cloudflare R2
- AWS S3
- Supabase Storage
