import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")


def send_match_email(to_email, item_name, matched_item, score):
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "🔔 Match Found on SemanticSeek"
        msg["From"] = EMAIL_USER
        msg["To"] = to_email

        html = f"""
        <html>
        <body style="font-family: Arial; background:#0b0b0f; color:#eee; padding:20px;">
            <h2 style="color:#7c8cff;">SemanticSeek</h2>
            <p>We found a potential match for your item:</p>

            <div style="background:#15151b; padding:15px; border-radius:10px;">
                <b>Your Item:</b> {item_name}<br>
                <b>Matched With:</b> {matched_item}<br>
                <b>Confidence:</b> {score}%
            </div>

            <p style="margin-top:15px;">Check your dashboard to take action.</p>
        </body>
        </html>
        """

        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, to_email, msg.as_string())

        print("✅ Email sent to", to_email)

    except Exception as e:
        print("❌ Email error:", e)
