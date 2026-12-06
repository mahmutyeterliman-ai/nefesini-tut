"""YENI YouTube kanalin icin token.json uretir. KENDI BILGISAYARINDA calistir (tarayici acilir):
    pip install google-auth-oauthlib
    python token_olustur.py
Google Cloud'dan indirdigin OAuth istemcisi (Masaustu uygulamasi) 'client_secret.json' adiyla bu klasorde olmali.
Tarayicida giris yaparken YENI kanalin bagli oldugu hesabi / markayi sec.
Cikan token.json'un TAMAMINI GitHub'da Settings > Secrets > Actions > TOKEN_JSON olarak kaydet. Dosyayi kimseyle paylasma, repoya koyma."""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube"]
flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
open("token.json", "w").write(creds.to_json())
print("\ntoken.json olusturuldu. Icerigini TOKEN_JSON secret'ina yapistir.")
