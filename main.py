"""
PAROL MENEJERI
--------------
Parollarni shifrlab saqlaydigan va saytlarni ochib beradigan oddiy ilova.

Ishga tushirish oldidan bir marta o'rnating:
    pip install cryptography pyperclip

Ishga tushirish:
    python parol_menejeri.py
"""

import base64
import getpass
import json
import os
import secrets
import string
import threading
import webbrowser

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

FAYL = "vault.json"  # shifrlangan ma'lumotlar shu faylda saqlanadi


# ---------------------------------------------------------------
# 1. XAVFSIZLIK QISMI (shifrlash)
# ---------------------------------------------------------------

def kalit_yasash(master_parol, tuz):
    """Asosiy paroldan shifrlash kalitini yasaydi.
    PBKDF2 - parolni ko'p marta aralashtirib, kalit hosil qiluvchi usul.
    Shu sababli asosiy parolning o'zini hech qayerda saqlamaymiz."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=tuz,
        iterations=480_000,
    )
    return base64.urlsafe_b64encode(kdf.derive(master_parol.encode("utf-8")))


def saqlash(yozuvlar, kalit, tuz):
    """Yozuvlar ro'yxatini shifrlab, faylga yozadi."""
    matn = json.dumps(yozuvlar, ensure_ascii=False).encode("utf-8")
    shifrlangan = Fernet(kalit).encrypt(matn)
    paket = {
        "tuz": base64.b64encode(tuz).decode(),
        "malumot": shifrlangan.decode(),
    }
    vaqtincha = FAYL + ".tmp"
    with open(vaqtincha, "w", encoding="utf-8") as f:
        json.dump(paket, f)
    os.replace(vaqtincha, FAYL)  # fayl buzilib qolmasligi uchun


def kirish():
    """Asosiy parol bilan kiradi. Qaytaradi: (yozuvlar, kalit, tuz)."""
    if not os.path.exists(FAYL):
        # Birinchi marta ishga tushirish: yangi asosiy parol yaratamiz
        print("Birinchi marta kiryapsiz. Asosiy parol yarating.")
        print("(Uni unutmang! Tiklab bo'lmaydi.)")
        while True:
            p1 = getpass.getpass("Yangi asosiy parol: ")
            p2 = getpass.getpass("Qayta kiriting: ")
            if len(p1) < 6:
                print("Parol kamida 6 belgi bo'lsin.")
            elif p1 != p2:
                print("Parollar mos kelmadi.")
            else:
                break
        tuz = os.urandom(16)
        kalit = kalit_yasash(p1, tuz)
        saqlash([], kalit, tuz)
        print("Seyf yaratildi!\n")
        return [], kalit, tuz

    with open(FAYL, encoding="utf-8") as f:
        paket = json.load(f)
    tuz = base64.b64decode(paket["tuz"])

    for urinish in range(3):
        parol = getpass.getpass("Asosiy parol: ")
        kalit = kalit_yasash(parol, tuz)
        try:
            matn = Fernet(kalit).decrypt(paket["malumot"].encode())
            return json.loads(matn.decode("utf-8")), kalit, tuz
        except InvalidToken:
            print("Noto'g'ri parol.")
    print("3 marta xato kiritdingiz. Dastur yopiladi.")
    raise SystemExit


# ---------------------------------------------------------------
# 2. YORDAMCHI FUNKSIYALAR
# ---------------------------------------------------------------

def parol_yaratish(uzunlik=16):
    """Tasodifiy xavfsiz parol yaratadi.
    'secrets' moduli 'random'dan xavfsizroq (parollar uchun mo'ljallangan)."""
    belgilar = string.ascii_letters + string.digits + "!@#$%^&*-_"
    while True:
        parol = "".join(secrets.choice(belgilar) for _ in range(uzunlik))
        # harf (kichik, katta), raqam va belgi bo'lishini tekshiramiz
        if (any(c.islower() for c in parol)
                and any(c.isupper() for c in parol)
                and any(c.isdigit() for c in parol)
                and any(c in "!@#$%^&*-_" for c in parol)):
            return parol


def nusxa_olish(matn):
    """Matnni clipboard'ga (nusxa buferiga) joylaydi."""
    try:
        import pyperclip
        pyperclip.copy(matn)
        return True
    except Exception:
        pass
    try:  # pyperclip bo'lmasa, tkinter bilan urinib ko'ramiz
        import tkinter
        oyna = tkinter.Tk()
        oyna.withdraw()
        oyna.clipboard_clear()
        oyna.clipboard_append(matn)
        oyna.update()
        oyna.destroy()
        return True
    except Exception:
        return False


# Oxirgi nusxa olingan maxfiy matn (parol). Bufer tozalanganda tekshirish uchun.
oxirgi_nusxa = None


def buferni_tozalash(matn=None):
    """Buferda hamon shu parol turgan bo'lsa, uni o'chiradi.
    Tekshiramiz, chunki foydalanuvchi buferga boshqa narsa nusxa olgan bo'lishi mumkin."""
    global oxirgi_nusxa
    matn = matn or oxirgi_nusxa
    if not matn:
        return
    try:
        import pyperclip
        if pyperclip.paste() == matn:
            pyperclip.copy("")
    except Exception:
        pass
    oxirgi_nusxa = None


def avto_tozalash(matn, soniya=30):
    """Parol nusxa olingach, 'soniya' dan keyin buferni avtomatik tozalaydi.
    Buning uchun alohida oqim (thread) va taymer ishlatiladi."""
    global oxirgi_nusxa
    oxirgi_nusxa = matn
    taymer = threading.Timer(soniya, buferni_tozalash, args=(matn,))
    taymer.daemon = True  # dastur yopilganda taymer ushlab turmaydi
    taymer.start()


def tanlash(yozuvlar, savol):
    """Ro'yxatdan raqam bo'yicha yozuv tanlatadi. Qaytaradi: indeks yoki None."""
    if not yozuvlar:
        print("Seyf bo'sh.")
        return None
    royxat_korsatish(yozuvlar)
    javob = input(savol).strip()
    if javob.isdigit() and 1 <= int(javob) <= len(yozuvlar):
        return int(javob) - 1
    print("Noto'g'ri raqam.")
    return None


def royxat_korsatish(yozuvlar):
    print("\n  №  Sayt                 Login")
    print("  " + "-" * 40)
    for i, y in enumerate(yozuvlar, 1):
        print(f"  {i:<3}{y['sayt']:<21}{y['login']}")
    print()


# ---------------------------------------------------------------
# 3. MENYU AMALLARI
# ---------------------------------------------------------------

def qoshish(yozuvlar):
    sayt = input("Sayt nomi (masalan, Instagram): ").strip()
    url = input("Sayt manzili (masalan, instagram.com): ").strip()
    login = input("Login yoki email: ").strip()
    if not sayt or not login:
        print("Sayt nomi va login bo'sh bo'lmasin.")
        return False
    tanlov = input("Parolni o'zim kiritaman (1) yoki ilova yaratsin (2)? ").strip()
    if tanlov == "2":
        parol = parol_yaratish()
        print("Yaratilgan parol:", parol)
    else:
        parol = getpass.getpass("Parol: ")
    if not parol:
        print("Parol bo'sh bo'lmasin.")
        return False
    yozuvlar.append({"sayt": sayt, "url": url, "login": login, "parol": parol})
    print("Saqlandi!")
    return True


def qidirish(yozuvlar):
    soz = input("Qidirish (sayt nomi): ").strip().lower()
    topilgan = [y for y in yozuvlar if soz in y["sayt"].lower()]
    if not topilgan:
        print("Hech narsa topilmadi.")
        return
    royxat_korsatish(topilgan)


def parolni_korish(yozuvlar):
    i = tanlash(yozuvlar, "Qaysi yozuvning parolini ko'rmoqchisiz (raqam)? ")
    if i is not None:
        y = yozuvlar[i]
        print(f"\n{y['sayt']} | login: {y['login']} | parol: {y['parol']}\n")


def saytni_ochish(yozuvlar):
    i = tanlash(yozuvlar, "Qaysi saytga kirmoqchisiz (raqam)? ")
    if i is None:
        return
    y = yozuvlar[i]
    if y["url"]:
        manzil = y["url"]
        if not manzil.startswith("http"):
            manzil = "https://" + manzil
        webbrowser.open(manzil)
        print("Sayt brauzerda ochildi.")
    else:
        print("Bu yozuvda sayt manzili yo'q.")

    # Avval login, keyin parolni nusxa olamiz
    if nusxa_olish(y["login"]):
        print(f"Login nusxa olindi: {y['login']}")
        input("Saytga loginni joylang (Ctrl+V), keyin Enter bosing... ")
        if nusxa_olish(y["parol"]):
            avto_tozalash(y["parol"], 30)
            print("Parol nusxa olindi. Uni ham joylang (Ctrl+V).")
            print("Xavfsizlik uchun bufer 30 soniyadan keyin tozalanadi.")
    else:
        print("Nusxa olib bo'lmadi. Login va parol:")
        print(f"  login: {y['login']}\n  parol: {y['parol']}")


def tahrirlash(yozuvlar):
    """Mavjud yozuvni o'zgartiradi. Enter bosilsa, eski qiymat qoladi."""
    i = tanlash(yozuvlar, "Qaysi yozuvni tahrirlamoqchisiz (raqam)? ")
    if i is None:
        return False
    y = yozuvlar[i]
    print("Eski qiymatni qoldirish uchun shunchaki Enter bosing.")

    sayt = input(f"Sayt nomi [{y['sayt']}]: ").strip()
    url = input(f"Sayt manzili [{y['url']}]: ").strip()
    login = input(f"Login [{y['login']}]: ").strip()
    tanlov = input("Parol: o'zgartirmayman (Enter), o'zim kiritaman (1), "
                   "ilova yaratsin (2): ").strip()

    o_zgardi = False
    if sayt:
        y["sayt"], o_zgardi = sayt, True
    if url:
        y["url"], o_zgardi = url, True
    if login:
        y["login"], o_zgardi = login, True
    if tanlov == "1":
        yangi_parol = getpass.getpass("Yangi parol: ")
        if yangi_parol:
            y["parol"], o_zgardi = yangi_parol, True
    elif tanlov == "2":
        y["parol"] = parol_yaratish()
        print("Yangi parol:", y["parol"])
        o_zgardi = True

    print("Yozuv yangilandi!" if o_zgardi else "Hech narsa o'zgartirilmadi.")
    return o_zgardi


def ochirish(yozuvlar):
    i = tanlash(yozuvlar, "Qaysi yozuvni o'chirmoqchisiz (raqam)? ")
    if i is None:
        return False
    if input(f"'{yozuvlar[i]['sayt']}' o'chirilsinmi? (ha/yo'q): ").lower() == "ha":
        yozuvlar.pop(i)
        print("O'chirildi.")
        return True
    return False


# ---------------------------------------------------------------
# 4. ASOSIY DASTUR
# ---------------------------------------------------------------

def main():
    print("=== PAROL MENEJERI ===\n")
    yozuvlar, kalit, tuz = kirish()

    while True:
        print("""
1. Yangi yozuv qo'shish
2. Barcha yozuvlarni ko'rish
3. Qidirish
4. Parolni ko'rish
5. Saytga kirish (brauzerda ochish + nusxa olish)
6. Yozuvni o'chirish
7. Tasodifiy parol yaratish
8. Yozuvni tahrirlash
0. Chiqish""")
        tanlov = input("Tanlang: ").strip()

        o_zgardi = False
        if tanlov == "1":
            o_zgardi = qoshish(yozuvlar)
        elif tanlov == "2":
            royxat_korsatish(yozuvlar) if yozuvlar else print("Seyf bo'sh.")
        elif tanlov == "3":
            qidirish(yozuvlar)
        elif tanlov == "4":
            parolni_korish(yozuvlar)
        elif tanlov == "5":
            saytni_ochish(yozuvlar)
        elif tanlov == "6":
            o_zgardi = ochirish(yozuvlar)
        elif tanlov == "7":
            print("Yangi parol:", parol_yaratish())
        elif tanlov == "8":
            o_zgardi = tahrirlash(yozuvlar)
        elif tanlov == "0":
            buferni_tozalash()  # chiqishdan oldin buferda parol qolmasin
            print("Xayr!")
            break
        else:
            print("Noto'g'ri tanlov.")

        if o_zgardi:
            saqlash(yozuvlar, kalit, tuz)


if __name__ == "__main__":
    main()