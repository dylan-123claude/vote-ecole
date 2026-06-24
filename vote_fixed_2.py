import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import qrcode
import os
import sys
import re
import random
import smtplib
import string
import threading
from email.mime.text import MIMEText
from PIL import Image, ImageTk
import io

# ─── BASE COULEURS ───────────────────────────────────────────────
BG        = "#F0F2F5"
WHITE     = "#FFFFFF"
PRIMARY   = "#1A56DB"
PRIMARY_H = "#1342B0"
DANGER    = "#E02424"
SUCCESS   = "#057A55"
BORDER    = "#D1D5DB"
TEXT      = "#111827"
TEXT2     = "#6B7280"
GOLD      = "#D97706"

ADMIN_CODE = "ADMIN123"

SMTP_SERVEUR        = "smtp.gmail.com"
SMTP_PORT           = 587
EMAIL_EXPEDITEUR    = "eljawaddylan@gmail.com"
EMAIL_MOT_DE_PASSE  = "govmhbegmevkhwqf"
NOM_EXPEDITEUR      = "Vote Électronique - École"

REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vote.db")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("""CREATE TABLE IF NOT EXISTS utilisateurs(
    identifiant TEXT PRIMARY KEY, a_vote INTEGER DEFAULT 0)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS candidats(
    nom TEXT PRIMARY KEY, votes INTEGER DEFAULT 0)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS inscriptions(
    email TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    prenom TEXT NOT NULL,
    identifiant TEXT,
    code_verif TEXT,
    verifie INTEGER DEFAULT 0)""")
cursor.execute("PRAGMA table_info(inscriptions)")
colonnes = [c[1] for c in cursor.fetchall()]
if "code_connexion" not in colonnes:
    cursor.execute("ALTER TABLE inscriptions ADD COLUMN code_connexion TEXT")
conn.commit()

QR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qrcodes")
os.makedirs(QR_DIR, exist_ok=True)

# ─── URL DE TON SITE WEB ─────────────────────────────────────────
# Mets ici l'URL de ta page Google Sites, GitHub Pages, etc.
# Quand quelqu'un scannera le QR code, il sera redirigé vers cette page.
URL_SITE = "file:///C:/Users/yanne/Downloads/index_1.html"   # ← REMPLACE PAR TON URL

# ─── HELPERS ─────────────────────────────────────────────────────
def creer_qr(identifiant):
    path = os.path.join(QR_DIR, f"{identifiant}.png")
    img = qrcode.QRCode(version=1, box_size=8, border=3,
        error_correction=qrcode.constants.ERROR_CORRECT_M)
    # ✅ SEULE LIGNE MODIFIÉE : le QR pointe vers ton site web
    img.add_data(f"{URL_SITE}?id={identifiant}")
    img.make(fit=True)
    qr_img = img.make_image(fill_color=PRIMARY, back_color="white")
    qr_img.save(path)
    return path

def generer_code():
    return "".join(random.choices(string.digits, k=6))

def generer_identifiant(prenom, nom):
    base = f"{prenom.strip().lower()}.{nom.strip().lower()}"
    base = re.sub(r"[^a-z0-9.]", "", base)
    ident = base
    suffixe = 1
    cursor.execute("SELECT identifiant FROM utilisateurs")
    existants = {row[0] for row in cursor.fetchall()}
    while ident in existants:
        suffixe += 1
        ident = f"{base}{suffixe}"
    return ident

def configuration_email_valide():
    if EMAIL_EXPEDITEUR.strip() in ("", "votre.adresse@gmail.com"):
        return False
    if EMAIL_MOT_DE_PASSE.strip() in ("", "xxxx xxxx xxxx xxxx"):
        return False
    if not REGEX_EMAIL.match(EMAIL_EXPEDITEUR.strip()):
        return False
    return True

def envoyer_email_code(destinataire, code, callback_resultat):
    if not configuration_email_valide():
        callback_resultat(False,
            "EMAIL_EXPEDITEUR / EMAIL_MOT_DE_PASSE ne sont pas configurés.")
        return

    def tache():
        try:
            sujet = "Votre code de vérification - Vote Électronique"
            corps = (
                f"Bonjour,\n\n"
                f"Voici votre code de vérification pour confirmer votre inscription "
                f"au vote électronique :\n\n"
                f"    {code}\n\n"
                f"Entrez ce code dans l'application pour finaliser votre inscription.\n"
                f"Si vous n'êtes pas à l'origine de cette demande, ignorez cet email.\n\n"
                f"— {NOM_EXPEDITEUR}"
            )
            msg = MIMEText(corps, "plain", "utf-8")
            msg["Subject"] = sujet
            msg["From"] = f"{NOM_EXPEDITEUR} <{EMAIL_EXPEDITEUR}>"
            msg["To"] = destinataire

            with smtplib.SMTP(SMTP_SERVEUR, SMTP_PORT, timeout=15) as serveur:
                serveur.ehlo()
                serveur.starttls()
                serveur.ehlo()
                serveur.login(EMAIL_EXPEDITEUR, EMAIL_MOT_DE_PASSE)
                serveur.sendmail(EMAIL_EXPEDITEUR, [destinataire], msg.as_string())

            callback_resultat(True, "Email envoyé avec succès.")
        except smtplib.SMTPAuthenticationError:
            callback_resultat(False, "Échec d'authentification SMTP.")
        except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, OSError):
            callback_resultat(False, "Impossible de joindre le serveur SMTP.")
        except Exception as e:
            callback_resultat(False, f"Erreur d'envoi de l'email : {e}")

    threading.Thread(target=tache, daemon=True).start()

def envoyer_email_code_connexion(destinataire, code, callback_resultat):
    if not configuration_email_valide():
        callback_resultat(False, "EMAIL_EXPEDITEUR / EMAIL_MOT_DE_PASSE ne sont pas configurés.")
        return

    def tache():
        try:
            sujet = "Votre code de connexion - Vote Électronique"
            corps = (
                f"Bonjour,\n\n"
                f"Voici votre code de connexion pour accéder à votre compte "
                f"électeur :\n\n"
                f"    {code}\n\n"
                f"Entrez ce code dans l'application pour vous connecter.\n"
                f"Si vous n'êtes pas à l'origine de cette demande, ignorez cet email.\n\n"
                f"— {NOM_EXPEDITEUR}"
            )
            msg = MIMEText(corps, "plain", "utf-8")
            msg["Subject"] = sujet
            msg["From"] = f"{NOM_EXPEDITEUR} <{EMAIL_EXPEDITEUR}>"
            msg["To"] = destinataire

            with smtplib.SMTP(SMTP_SERVEUR, SMTP_PORT, timeout=15) as serveur:
                serveur.ehlo()
                serveur.starttls()
                serveur.ehlo()
                serveur.login(EMAIL_EXPEDITEUR, EMAIL_MOT_DE_PASSE)
                serveur.sendmail(EMAIL_EXPEDITEUR, [destinataire], msg.as_string())

            callback_resultat(True, "Email envoyé avec succès.")
        except smtplib.SMTPAuthenticationError:
            callback_resultat(False, "Échec d'authentification SMTP.")
        except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, OSError):
            callback_resultat(False, "Impossible de joindre le serveur SMTP.")
        except Exception as e:
            callback_resultat(False, f"Erreur d'envoi de l'email : {e}")

    threading.Thread(target=tache, daemon=True).start()

def btn(parent, text, cmd, color=PRIMARY, fg="white", width=None):
    b = tk.Button(parent, text=text, command=cmd,
        bg=color, fg=fg, activebackground=PRIMARY_H, activeforeground="white",
        font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
        padx=14, pady=7, border=0)
    if width:
        b.config(width=width)
    def on_enter(e): b.config(bg=PRIMARY_H if color==PRIMARY else color)
    def on_leave(e): b.config(bg=color)
    b.bind("<Enter>", on_enter)
    b.bind("<Leave>", on_leave)
    return b

def entry(parent, **kw):
    e = tk.Entry(parent, font=("Segoe UI", 11), relief="flat",
        bg=WHITE, fg=TEXT, insertbackground=PRIMARY,
        highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=PRIMARY, **kw)
    return e

def label(parent, text, size=11, color=TEXT, bold=False, **kw):
    f = ("Segoe UI", size, "bold") if bold else ("Segoe UI", size)
    return tk.Label(parent, text=text, font=f, bg=parent["bg"] if hasattr(parent,"__getitem__") else BG,
        fg=color, **kw)

def card(parent, **kw):
    f = tk.Frame(parent, bg=WHITE, relief="flat",
        highlightthickness=1, highlightbackground=BORDER, **kw)
    return f

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Vote Électronique")
        self.geometry("900x660")
        self.minsize(760, 580)
        self.configure(bg=BG)
        self.resizable(True, True)
        try:
            self.iconbitmap(default="")
        except:
            pass
        self._build()

    def _build(self):
        hdr = tk.Frame(self, bg=PRIMARY, height=60)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="🗳  Vote Électronique", font=("Segoe UI", 16, "bold"),
            bg=PRIMARY, fg="white").pack(side="left", padx=20, pady=12)
        tk.Label(hdr, text="Système de vote sécurisé", font=("Segoe UI", 10),
            bg=PRIMARY, fg="#BFD7FF").pack(side="left", padx=6, pady=12)

        self.tab_btns = {}
        self.panels = {}
        nav = tk.Frame(self, bg=WHITE, height=46,
            highlightthickness=1, highlightbackground=BORDER)
        nav.pack(fill="x")
        nav.pack_propagate(False)
        for i, (key, ico, txt) in enumerate([
            ("inscription", "📝", " Inscription"),
            ("connexion",   "🔑", " Connexion"),
            ("vote",        "☑",  " Voter"),
            ("results",     "📊", " Résultats"),
            ("admin",       "⚙",  " Administration"),
            ("qrcode",      "📱", " QR Code"),
        ]):
            b = tk.Button(nav, text=ico+txt, font=("Segoe UI", 10, "bold"),
                bg=WHITE, fg=TEXT2, relief="flat", cursor="hand2",
                padx=18, pady=10, border=0,
                command=lambda k=key: self.show(k))
            b.pack(side="left")
            self.tab_btns[key] = b

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(fill="both", expand=True, padx=20, pady=16)

        self.panels["inscription"] = PanelInscription(self.content)
        self.panels["connexion"]   = PanelConnexion(self.content)
        self.panels["vote"]        = PanelVote(self.content)
        self.panels["results"]     = PanelResults(self.content)
        self.panels["admin"]       = PanelAdmin(self.content)
        self.panels["qrcode"]      = PanelQRCode(self.content)

        self.show("inscription")

    def show(self, key):
        for k, p in self.panels.items():
            p.pack_forget()
            self.tab_btns[k].config(bg=WHITE, fg=TEXT2)
        self.panels[key].pack(fill="both", expand=True)
        self.tab_btns[key].config(bg=BG, fg=PRIMARY)
        if key == "results":
            self.panels["results"].refresh()


class PanelInscription(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.email_en_attente = None
        self._build()

    def _build(self):
        wrapper = tk.Frame(self, bg=BG)
        wrapper.pack(expand=True)

        self.card = card(wrapper)
        self.card.pack(pady=10)
        self.inner = tk.Frame(self.card, bg=WHITE)
        self.inner.pack(padx=36, pady=28)

        self._build_etape_formulaire()

    def _build_etape_formulaire(self):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="📝", font=("Segoe UI", 28), bg=WHITE, fg=PRIMARY).pack()
        label(self.inner, "Créer mon compte électeur", 14, bold=True).pack(pady=(4,2))
        label(self.inner, "Saisissez vos informations pour vous inscrire", 10, TEXT2).pack(pady=(0,16))

        form = tk.Frame(self.inner, bg=WHITE)
        form.pack()

        label(form, "Prénom", 10, TEXT2).grid(row=0, column=0, sticky="w", pady=(0,2))
        self.prenom_var = tk.StringVar()
        e1 = entry(form, textvariable=self.prenom_var, width=30)
        e1.grid(row=1, column=0, pady=(0,10), ipady=5)

        label(form, "Nom", 10, TEXT2).grid(row=2, column=0, sticky="w", pady=(0,2))
        self.nom_var = tk.StringVar()
        e2 = entry(form, textvariable=self.nom_var, width=30)
        e2.grid(row=3, column=0, pady=(0,10), ipady=5)

        label(form, "Adresse email", 10, TEXT2).grid(row=4, column=0, sticky="w", pady=(0,2))
        self.email_var = tk.StringVar()
        e3 = entry(form, textvariable=self.email_var, width=30)
        e3.grid(row=5, column=0, pady=(0,14), ipady=5)
        e3.bind("<Return>", lambda e: self._envoyer_code())

        self.btn_envoyer = btn(form, "Recevoir mon code par email →", self._envoyer_code, width=30)
        self.btn_envoyer.grid(row=6, column=0)

        self.msg = label(self.inner, "", 10, TEXT2, wraplength=320, justify="left")
        self.msg.pack(pady=(10,0))

    def _envoyer_code(self):
        prenom = self.prenom_var.get().strip()
        nom = self.nom_var.get().strip()
        email = self.email_var.get().strip().lower()

        if not prenom or not nom:
            self._set_msg("⚠  Veuillez saisir votre prénom et votre nom.", GOLD)
            return
        if not REGEX_EMAIL.match(email):
            self._set_msg("⚠  Veuillez saisir une adresse email valide.", GOLD)
            return

        cursor.execute("SELECT verifie, identifiant FROM inscriptions WHERE email=?", (email,))
        existant = cursor.fetchone()
        if existant and existant[0] == 1:
            self._set_msg(
                f"ℹ  Cet email est déjà inscrit et vérifié.\n"
                f"Identifiant de vote : {existant[1]}", PRIMARY)
            return

        if not configuration_email_valide():
            self._set_msg(
                "✖  La configuration email n'a pas encore été renseignée.", DANGER)
            return

        code = generer_code()
        cursor.execute("""INSERT INTO inscriptions(email, nom, prenom, code_verif, verifie)
                           VALUES (?,?,?,?,0)
                           ON CONFLICT(email) DO UPDATE SET
                               nom=excluded.nom, prenom=excluded.prenom,
                               code_verif=excluded.code_verif, verifie=0""",
                       (email, nom, prenom, code))
        conn.commit()

        self.email_en_attente = email
        self.btn_envoyer.config(state="disabled", text="Envoi en cours...")
        self._set_msg("⏳  Envoi de l'email en cours, veuillez patienter...", TEXT2)

        def apres_envoi(succes, message):
            self.after(0, lambda: self._traiter_resultat_envoi(succes, message, email))

        envoyer_email_code(email, code, apres_envoi)

    def _traiter_resultat_envoi(self, succes, message, email):
        self.btn_envoyer.config(state="normal", text="Recevoir mon code par email →")
        if succes:
            self._set_msg(f"✔  Un code a été envoyé à {email}.", SUCCESS)
            self._build_etape_verification(email)
        else:
            self._set_msg(f"✖  {message}", DANGER)

    def _build_etape_verification(self, email):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="✉", font=("Segoe UI", 28), bg=WHITE, fg=PRIMARY).pack()
        label(self.inner, "Vérifiez votre email", 14, bold=True).pack(pady=(4,2))
        label(self.inner, f"Entrez le code à 6 chiffres envoyé à\n{email}", 10, TEXT2,
              justify="center").pack(pady=(0,16))

        self.code_var = tk.StringVar()
        code_entry = entry(self.inner, textvariable=self.code_var, width=16,
                            justify="center")
        code_entry.config(font=("Segoe UI", 16, "bold"))
        code_entry.pack(pady=(0,12), ipady=8)
        code_entry.bind("<Return>", lambda e: self._verifier_code(email))
        code_entry.focus_set()

        btn(self.inner, "✔  Valider le code", lambda: self._verifier_code(email),
            SUCCESS, width=30).pack(pady=(0,8))

        row = tk.Frame(self.inner, bg=WHITE)
        row.pack()
        link = tk.Label(row, text="Renvoyer le code", font=("Segoe UI", 9, "underline"),
                         bg=WHITE, fg=PRIMARY, cursor="hand2")
        link.pack(side="left")
        link.bind("<Button-1>", lambda e: self._build_etape_formulaire())

        self.msg = label(self.inner, "", 10, TEXT2, wraplength=320, justify="left")
        self.msg.pack(pady=(10,0))

    def _verifier_code(self, email):
        code_saisi = self.code_var.get().strip()
        cursor.execute("SELECT code_verif, nom, prenom FROM inscriptions WHERE email=?", (email,))
        row = cursor.fetchone()
        if not row:
            self._set_msg("✖  Inscription introuvable. Recommencez.", DANGER)
            return
        code_attendu, nom, prenom = row
        if code_saisi != code_attendu:
            self._set_msg("✖  Code incorrect. Vérifiez votre email et réessayez.", DANGER)
            return

        identifiant = generer_identifiant(prenom, nom)
        try:
            cursor.execute("INSERT INTO utilisateurs VALUES (?,0)", (identifiant,))
        except sqlite3.IntegrityError:
            pass
        cursor.execute("""UPDATE inscriptions SET verifie=1, identifiant=?
                           WHERE email=?""", (identifiant, email))
        conn.commit()
        creer_qr(identifiant)

        self._build_etape_succes(identifiant, email)

    def _build_etape_succes(self, identifiant, email):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="✔", font=("Segoe UI", 32), bg=WHITE, fg=SUCCESS).pack()
        label(self.inner, "Inscription confirmée !", 14, bold=True).pack(pady=(4,2))
        label(self.inner, "Votre compte électeur est prêt.", 10, TEXT2).pack(pady=(0,14))

        info = card(self.inner)
        info.pack(fill="x", pady=(0,14))
        info_in = tk.Frame(info, bg=WHITE)
        info_in.pack(padx=16, pady=12)
        label(info_in, "Votre identifiant de vote :", 9, TEXT2).pack(anchor="w")
        tk.Label(info_in, text=identifiant, font=("Segoe UI", 14, "bold"),
                 bg=WHITE, fg=PRIMARY).pack(anchor="w")

        try:
            path = os.path.join(QR_DIR, f"{identifiant}.png")
            img = Image.open(path).resize((140, 140), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            qr_lbl = tk.Label(self.inner, image=photo, bg=WHITE)
            qr_lbl.image = photo
            qr_lbl.pack(pady=(0,10))
        except Exception:
            pass

        label(self.inner, "Scannez ce QR code pour accéder directement au site de vote.",
              9, TEXT2, justify="center").pack(pady=(0,12))

        btn(self.inner, "Nouvelle inscription", self._build_etape_formulaire, width=30).pack()

    def _set_msg(self, txt, color):
        self.msg.config(text=txt, fg=color)


class PanelConnexion(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.email_en_attente = None
        self._build()

    def _build(self):
        wrapper = tk.Frame(self, bg=BG)
        wrapper.pack(expand=True)

        self.card = card(wrapper)
        self.card.pack(pady=10)
        self.inner = tk.Frame(self.card, bg=WHITE)
        self.inner.pack(padx=36, pady=28)

        self._build_etape_formulaire()

    def _build_etape_formulaire(self):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="🔑", font=("Segoe UI", 28), bg=WHITE, fg=PRIMARY).pack()
        label(self.inner, "Connexion à mon compte", 14, bold=True).pack(pady=(4,2))
        label(self.inner, "Retrouvez votre identifiant de vote", 10, TEXT2).pack(pady=(0,16))

        form = tk.Frame(self.inner, bg=WHITE)
        form.pack()

        label(form, "Prénom", 10, TEXT2).grid(row=0, column=0, sticky="w", pady=(0,2))
        self.prenom_var = tk.StringVar()
        e1 = entry(form, textvariable=self.prenom_var, width=30)
        e1.grid(row=1, column=0, pady=(0,10), ipady=5)

        label(form, "Nom", 10, TEXT2).grid(row=2, column=0, sticky="w", pady=(0,2))
        self.nom_var = tk.StringVar()
        e2 = entry(form, textvariable=self.nom_var, width=30)
        e2.grid(row=3, column=0, pady=(0,10), ipady=5)

        label(form, "Adresse email", 10, TEXT2).grid(row=4, column=0, sticky="w", pady=(0,2))
        self.email_var = tk.StringVar()
        e3 = entry(form, textvariable=self.email_var, width=30)
        e3.grid(row=5, column=0, pady=(0,14), ipady=5)
        e3.bind("<Return>", lambda e: self._envoyer_code())

        self.btn_envoyer = btn(form, "Recevoir mon code par email →", self._envoyer_code, width=30)
        self.btn_envoyer.grid(row=6, column=0)

        self.msg = label(self.inner, "", 10, TEXT2, wraplength=320, justify="left")
        self.msg.pack(pady=(10,0))

    def _envoyer_code(self):
        prenom = self.prenom_var.get().strip()
        nom = self.nom_var.get().strip()
        email = self.email_var.get().strip().lower()

        if not prenom or not nom:
            self._set_msg("⚠  Veuillez saisir votre prénom et votre nom.", GOLD)
            return
        if not REGEX_EMAIL.match(email):
            self._set_msg("⚠  Veuillez saisir une adresse email valide.", GOLD)
            return

        cursor.execute("""SELECT nom, prenom, verifie, identifiant FROM inscriptions
                           WHERE email=?""", (email,))
        row = cursor.fetchone()
        if row is None:
            self._set_msg("✖  Aucun compte trouvé avec cet email.", DANGER)
            return
        nom_bdd, prenom_bdd, verifie, identifiant = row
        if verifie != 1:
            self._set_msg("✖  Ce compte n'a pas encore été vérifié.", DANGER)
            return
        if nom_bdd.strip().lower() != nom.lower() or prenom_bdd.strip().lower() != prenom.lower():
            self._set_msg("✖  Le nom/prénom ne correspond pas à cet email.", DANGER)
            return

        if not configuration_email_valide():
            self._set_msg("✖  La configuration email n'a pas encore été renseignée.", DANGER)
            return

        code = generer_code()
        cursor.execute("UPDATE inscriptions SET code_connexion=? WHERE email=?", (code, email))
        conn.commit()

        self.email_en_attente = email
        self.identifiant_attendu = identifiant
        self.btn_envoyer.config(state="disabled", text="Envoi en cours...")
        self._set_msg("⏳  Envoi de l'email en cours, veuillez patienter...", TEXT2)

        def apres_envoi(succes, message):
            self.after(0, lambda: self._traiter_resultat_envoi(succes, message, email))

        envoyer_email_code_connexion(email, code, apres_envoi)

    def _traiter_resultat_envoi(self, succes, message, email):
        self.btn_envoyer.config(state="normal", text="Recevoir mon code par email →")
        if succes:
            self._set_msg(f"✔  Un code a été envoyé à {email}.", SUCCESS)
            self._build_etape_verification(email)
        else:
            self._set_msg(f"✖  {message}", DANGER)

    def _build_etape_verification(self, email):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="✉", font=("Segoe UI", 28), bg=WHITE, fg=PRIMARY).pack()
        label(self.inner, "Vérifiez votre email", 14, bold=True).pack(pady=(4,2))
        label(self.inner, f"Entrez le code à 6 chiffres envoyé à\n{email}", 10, TEXT2,
              justify="center").pack(pady=(0,16))

        self.code_var = tk.StringVar()
        code_entry = entry(self.inner, textvariable=self.code_var, width=16,
                            justify="center")
        code_entry.config(font=("Segoe UI", 16, "bold"))
        code_entry.pack(pady=(0,12), ipady=8)
        code_entry.bind("<Return>", lambda e: self._verifier_code(email))
        code_entry.focus_set()

        btn(self.inner, "✔  Valider le code", lambda: self._verifier_code(email),
            SUCCESS, width=30).pack(pady=(0,8))

        row = tk.Frame(self.inner, bg=WHITE)
        row.pack()
        link = tk.Label(row, text="Renvoyer le code", font=("Segoe UI", 9, "underline"),
                         bg=WHITE, fg=PRIMARY, cursor="hand2")
        link.pack(side="left")
        link.bind("<Button-1>", lambda e: self._build_etape_formulaire())

        self.msg = label(self.inner, "", 10, TEXT2, wraplength=320, justify="left")
        self.msg.pack(pady=(10,0))

    def _verifier_code(self, email):
        code_saisi = self.code_var.get().strip()
        cursor.execute("SELECT code_connexion, identifiant FROM inscriptions WHERE email=?", (email,))
        row = cursor.fetchone()
        if not row:
            self._set_msg("✖  Compte introuvable. Recommencez.", DANGER)
            return
        code_attendu, identifiant = row
        if not code_attendu or code_saisi != code_attendu:
            self._set_msg("✖  Code incorrect. Vérifiez votre email et réessayez.", DANGER)
            return

        cursor.execute("UPDATE inscriptions SET code_connexion=NULL WHERE email=?", (email,))
        conn.commit()
        self._build_etape_succes(identifiant)

    def _build_etape_succes(self, identifiant):
        for w in self.inner.winfo_children():
            w.destroy()

        tk.Label(self.inner, text="✔", font=("Segoe UI", 32), bg=WHITE, fg=SUCCESS).pack()
        label(self.inner, "Connexion réussie !", 14, bold=True).pack(pady=(4,2))
        label(self.inner, "Voici à nouveau les informations de votre compte.", 10, TEXT2).pack(pady=(0,14))

        info = card(self.inner)
        info.pack(fill="x", pady=(0,14))
        info_in = tk.Frame(info, bg=WHITE)
        info_in.pack(padx=16, pady=12)
        label(info_in, "Votre identifiant de vote :", 9, TEXT2).pack(anchor="w")
        tk.Label(info_in, text=identifiant, font=("Segoe UI", 14, "bold"),
                 bg=WHITE, fg=PRIMARY).pack(anchor="w")

        try:
            path = os.path.join(QR_DIR, f"{identifiant}.png")
            img = Image.open(path).resize((140, 140), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            qr_lbl = tk.Label(self.inner, image=photo, bg=WHITE)
            qr_lbl.image = photo
            qr_lbl.pack(pady=(0,10))
        except Exception:
            pass

        label(self.inner, "Scannez ce QR code pour accéder directement au site de vote.",
              9, TEXT2, justify="center").pack(pady=(0,12))

        btn(self.inner, "Se déconnecter", self._build_etape_formulaire, width=30).pack()

    def _set_msg(self, txt, color):
        self.msg.config(text=txt, fg=color)


class PanelVote(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.current_id = None
        self.selected_candidat = tk.StringVar()
        self._build()

    def _build(self):
        c1 = card(self)
        c1.pack(fill="x", pady=(0,12))
        inner = tk.Frame(c1, bg=WHITE)
        inner.pack(fill="x", padx=20, pady=16)
        label(inner, "Identification de l'électeur", 13, bold=True).pack(anchor="w")
        label(inner, "Entrez ou scannez votre identifiant élève", 10, TEXT2).pack(anchor="w", pady=(2,10))
        row = tk.Frame(inner, bg=WHITE)
        row.pack(fill="x")
        self.id_var = tk.StringVar()
        self.id_entry = entry(row, textvariable=self.id_var, width=28)
        self.id_entry.pack(side="left", ipady=5)
        self.id_entry.bind("<Return>", lambda e: self.charger())
        btn(row, "Continuer →", self.charger).pack(side="left", padx=10)
        self.msg_id = label(inner, "", 10, TEXT2)
        self.msg_id.pack(anchor="w", pady=(6,0))

        self.c2 = card(self)
        self.c2.pack(fill="both", expand=True)
        self.vote_inner = tk.Frame(self.c2, bg=WHITE)
        self.vote_inner.pack(fill="both", expand=True, padx=20, pady=16)
        label(self.vote_inner, "Choisissez un candidat", 13, bold=True).pack(anchor="w")
        label(self.vote_inner, "Sélectionnez puis confirmez votre vote", 10, TEXT2).pack(anchor="w", pady=(2,10))
        self.radio_frame = tk.Frame(self.vote_inner, bg=WHITE)
        self.radio_frame.pack(fill="x")
        self.confirm_btn = btn(self.vote_inner, "✔  Confirmer mon vote", self.confirmer, SUCCESS)
        self.confirm_btn.pack(anchor="w", pady=(12,0))
        self.msg_vote = label(self.vote_inner, "", 10, TEXT2)
        self.msg_vote.pack(anchor="w", pady=(6,0))
        self.c2.pack_forget()

    def charger(self):
        ident = self.id_var.get().strip()
        if not ident:
            self._msg(self.msg_id, "⚠  Entrez votre identifiant.", GOLD)
            return
        cursor.execute("SELECT a_vote FROM utilisateurs WHERE identifiant=?", (ident,))
        r = cursor.fetchone()
        if r is None:
            self._msg(self.msg_id, "✖  Identifiant inconnu.", DANGER)
            return
        if r[0] == 1:
            self._msg(self.msg_id, "✖  Vous avez déjà voté.", DANGER)
            return
        cursor.execute("SELECT nom FROM candidats")
        cands = [row[0] for row in cursor.fetchall()]
        if not cands:
            self._msg(self.msg_id, "✖  Aucun candidat enregistré.", DANGER)
            return
        self.current_id = ident
        self._msg(self.msg_id, f"✔  Électeur identifié : {ident}", SUCCESS)
        for w in self.radio_frame.winfo_children():
            w.destroy()
        self.selected_candidat.set("")
        for c in cands:
            rb = tk.Radiobutton(self.radio_frame, text=f"  {c}",
                variable=self.selected_candidat, value=c,
                font=("Segoe UI", 11), bg=WHITE, fg=TEXT,
                activebackground=WHITE, selectcolor=PRIMARY,
                relief="flat", cursor="hand2")
            rb.pack(anchor="w", pady=3)
        self.c2.pack(fill="both", expand=True)

    def confirmer(self):
        choix = self.selected_candidat.get()
        if not choix:
            self._msg(self.msg_vote, "⚠  Sélectionnez un candidat.", GOLD)
            return
        if not messagebox.askyesno("Confirmer", f"Voter pour  « {choix} » ?\nCette action est irréversible."):
            return
        cursor.execute("UPDATE candidats SET votes=votes+1 WHERE nom=?", (choix,))
        cursor.execute("UPDATE utilisateurs SET a_vote=1 WHERE identifiant=?", (self.current_id,))
        conn.commit()
        self._msg(self.msg_vote, f"✔  Vote pour « {choix} » enregistré !", SUCCESS)
        self.c2.pack_forget()
        self.id_var.set("")
        self._msg(self.msg_id, "", TEXT2)
        self.current_id = None

    def _msg(self, lbl, txt, color):
        lbl.config(text=txt, fg=color)


class PanelResults(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0,12))
        self.metrics = {}
        for key, lbl in [("votes","Votes exprimés"),("inscrits","Électeurs inscrits"),("part","Participation")]:
            c = card(top)
            c.pack(side="left", fill="x", expand=True, padx=(0,10))
            inner = tk.Frame(c, bg=WHITE)
            inner.pack(fill="x", padx=16, pady=12)
            v = tk.Label(inner, text="–", font=("Segoe UI", 22, "bold"), bg=WHITE, fg=PRIMARY)
            v.pack()
            tk.Label(inner, text=lbl, font=("Segoe UI", 10), bg=WHITE, fg=TEXT2).pack()
            self.metrics[key] = v

        c2 = card(self)
        c2.pack(fill="both", expand=True)
        inner2 = tk.Frame(c2, bg=WHITE)
        inner2.pack(fill="both", expand=True, padx=20, pady=16)
        hrow = tk.Frame(inner2, bg=WHITE)
        hrow.pack(fill="x")
        label(hrow, "Résultats détaillés", 13, bold=True).pack(side="left")
        btn(hrow, "↻ Actualiser", self.refresh, width=12).pack(side="right")
        self.bars_frame = tk.Frame(inner2, bg=WHITE)
        self.bars_frame.pack(fill="both", expand=True, pady=(12,0))

    def refresh(self):
        cursor.execute("SELECT * FROM candidats ORDER BY votes DESC")
        cands = cursor.fetchall()
        cursor.execute("SELECT COUNT(*), SUM(a_vote) FROM utilisateurs")
        inscrits, ayant_vote = cursor.fetchone()
        inscrits = inscrits or 0
        ayant_vote = ayant_vote or 0
        total = sum(v for _, v in cands)
        part = f"{round(ayant_vote/inscrits*100)}%" if inscrits else "0%"
        self.metrics["votes"].config(text=str(total))
        self.metrics["inscrits"].config(text=str(inscrits))
        self.metrics["part"].config(text=part)
        for w in self.bars_frame.winfo_children():
            w.destroy()
        if not cands:
            label(self.bars_frame, "Aucun candidat enregistré.", 11, TEXT2).pack(pady=30)
            return
        for nom, votes in cands:
            pct = round(votes / total * 100) if total else 0
            row = tk.Frame(self.bars_frame, bg=WHITE)
            row.pack(fill="x", pady=5)
            tk.Label(row, text=nom, font=("Segoe UI", 11, "bold"),
                bg=WHITE, fg=TEXT, width=18, anchor="w").pack(side="left")
            bar_bg = tk.Frame(row, bg=BORDER, height=14)
            bar_bg.pack(side="left", fill="x", expand=True, padx=8)
            bar_bg.pack_propagate(False)
            if pct > 0:
                bar_fill = tk.Frame(bar_bg, bg=PRIMARY, height=14)
                bar_fill.place(relwidth=pct/100, relheight=1)
            tk.Label(row, text=f"{votes} vote{'s' if votes!=1 else ''} ({pct}%)",
                font=("Segoe UI", 10), bg=WHITE, fg=TEXT2, width=18, anchor="e").pack(side="left")


class PanelAdmin(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.logged_in = False
        self._build_gate()

    def _build_gate(self):
        self.gate = card(self)
        self.gate.pack(expand=True)
        inner = tk.Frame(self.gate, bg=WHITE)
        inner.pack(padx=40, pady=32)
        tk.Label(inner, text="⚙", font=("Segoe UI", 32), bg=WHITE, fg=PRIMARY).pack()
        label(inner, "Accès administrateur", 14, bold=True).pack(pady=(4,2))
        label(inner, "Entrez le code administrateur", 10, TEXT2).pack()
        self.pwd_var = tk.StringVar()
        self.pwd_entry = entry(inner, textvariable=self.pwd_var, show="●", width=24)
        self.pwd_entry.pack(pady=12, ipady=5)
        self.pwd_entry.bind("<Return>", lambda e: self._check())
        btn(inner, "Se connecter", self._check).pack()
        self.gate_msg = label(inner, "", 10, DANGER)
        self.gate_msg.pack(pady=(6,0))

    def _check(self):
        if self.pwd_var.get() == ADMIN_CODE:
            self.gate.pack_forget()
            self._build_admin()
        else:
            self.gate_msg.config(text="✖  Code incorrect.")

    def _build_admin(self):
        self.admin_frame = tk.Frame(self, bg=BG)
        self.admin_frame.pack(fill="both", expand=True)

        cols = tk.Frame(self.admin_frame, bg=BG)
        cols.pack(fill="both", expand=True)

        left = card(cols)
        left.pack(side="left", fill="both", expand=True, padx=(0,8))
        linr = tk.Frame(left, bg=WHITE)
        linr.pack(fill="both", expand=True, padx=16, pady=14)
        label(linr, "👤  Électeurs", 13, bold=True).pack(anchor="w")
        label(linr, "Ajouter et gérer les élèves inscrits", 10, TEXT2).pack(anchor="w", pady=(2,8))
        row = tk.Frame(linr, bg=WHITE)
        row.pack(fill="x")
        self.eleve_var = tk.StringVar()
        self.eleve_entry = entry(row, textvariable=self.eleve_var, width=16)
        self.eleve_entry.pack(side="left", ipady=4)
        self.eleve_entry.bind("<Return>", lambda e: self._ajouter_eleve())
        btn(row, "+ Ajouter", self._ajouter_eleve).pack(side="left", padx=6)
        self.eleve_msg = label(linr, "", 9, SUCCESS)
        self.eleve_msg.pack(anchor="w", pady=(3,5))
        tk.Frame(linr, bg=BORDER, height=1).pack(fill="x", pady=4)
        self.eleve_list = tk.Frame(linr, bg=WHITE)
        self.eleve_list.pack(fill="both", expand=True)
        self.qr_label = tk.Label(linr, bg=WHITE)
        self.qr_label.pack(pady=(8,0))
        self.qr_info = label(linr, "", 9, TEXT2)
        self.qr_info.pack()

        right = card(cols)
        right.pack(side="left", fill="both", expand=True)
        rinr = tk.Frame(right, bg=WHITE)
        rinr.pack(fill="both", expand=True, padx=16, pady=14)
        label(rinr, "🏆  Candidats", 13, bold=True).pack(anchor="w")
        label(rinr, "Ajouter et gérer les candidats au vote", 10, TEXT2).pack(anchor="w", pady=(2,8))
        row2 = tk.Frame(rinr, bg=WHITE)
        row2.pack(fill="x")
        self.cand_var = tk.StringVar()
        self.cand_entry = entry(row2, textvariable=self.cand_var, width=16)
        self.cand_entry.pack(side="left", ipady=4)
        self.cand_entry.bind("<Return>", lambda e: self._ajouter_candidat())
        btn(row2, "+ Ajouter", self._ajouter_candidat).pack(side="left", padx=6)
        self.cand_msg = label(rinr, "", 9, SUCCESS)
        self.cand_msg.pack(anchor="w", pady=(3,5))
        tk.Frame(rinr, bg=BORDER, height=1).pack(fill="x", pady=4)
        self.cand_list = tk.Frame(rinr, bg=WHITE)
        self.cand_list.pack(fill="both", expand=True)

        inscr = card(self.admin_frame)
        inscr.pack(fill="both", expand=True, pady=(10,0))
        iinr = tk.Frame(inscr, bg=WHITE)
        iinr.pack(fill="both", expand=True, padx=16, pady=14)
        hrow = tk.Frame(iinr, bg=WHITE)
        hrow.pack(fill="x")
        label(hrow, "📧  Inscriptions par email", 13, bold=True).pack(side="left")
        btn(hrow, "↻ Actualiser", self._refresh_lists, width=12).pack(side="right")
        label(iinr, "Électeurs inscrits via le formulaire d'inscription", 10, TEXT2).pack(anchor="w", pady=(2,8))
        self.inscr_list = tk.Frame(iinr, bg=WHITE)
        self.inscr_list.pack(fill="both", expand=True)

        bottom = tk.Frame(self.admin_frame, bg=BG)
        bottom.pack(fill="x", pady=(8,0))
        btn(bottom, "⬡  Réinitialiser les votes", self._reset_votes, DANGER).pack(side="left")
        btn(bottom, "✖  Déconnexion", self._logout, BORDER, TEXT).pack(side="right")

        self._refresh_lists()

    def _ajouter_eleve(self):
        ident = self.eleve_var.get().strip()
        if not ident:
            return
        try:
            cursor.execute("INSERT INTO utilisateurs VALUES (?,0)", (ident,))
            conn.commit()
            qr_path = creer_qr(ident)
            self._show_qr(qr_path, ident)
            self.eleve_msg.config(text=f"✔  {ident} ajouté — QR généré", fg=SUCCESS)
        except sqlite3.IntegrityError:
            self.eleve_msg.config(text="✖  Identifiant déjà existant.", fg=DANGER)
        self.eleve_var.set("")
        self._refresh_lists()

    def _show_qr(self, path, ident):
        try:
            img = Image.open(path).resize((120, 120), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            self.qr_label.config(image=photo)
            self.qr_label.image = photo
            self.qr_info.config(text=f"QR : {ident}  •  {os.path.basename(path)}")
        except Exception as e:
            self.qr_info.config(text=f"QR généré : {path}")

    def _ajouter_candidat(self):
        nom = self.cand_var.get().strip()
        if not nom:
            return
        try:
            cursor.execute("INSERT INTO candidats VALUES (?,0)", (nom,))
            conn.commit()
            self.cand_msg.config(text=f"✔  {nom} ajouté", fg=SUCCESS)
        except sqlite3.IntegrityError:
            self.cand_msg.config(text="✖  Candidat déjà existant.", fg=DANGER)
        self.cand_var.set("")
        self._refresh_lists()

    def _supprimer_eleve(self, ident):
        if messagebox.askyesno("Supprimer", f"Supprimer l'électeur « {ident} » ?"):
            cursor.execute("DELETE FROM utilisateurs WHERE identifiant=?", (ident,))
            cursor.execute("DELETE FROM inscriptions WHERE identifiant=?", (ident,))
            conn.commit()
            self._refresh_lists()

    def _supprimer_candidat(self, nom):
        if messagebox.askyesno("Supprimer", f"Supprimer le candidat « {nom} » ?"):
            cursor.execute("DELETE FROM candidats WHERE nom=?", (nom,))
            conn.commit()
            self._refresh_lists()

    def _supprimer_inscription(self, email):
        if messagebox.askyesno("Supprimer", f"Supprimer l'inscription « {email} » ?"):
            cursor.execute("DELETE FROM inscriptions WHERE email=?", (email,))
            conn.commit()
            self._refresh_lists()

    def _reset_votes(self):
        if messagebox.askyesno("Réinitialiser", "Remettre tous les votes à zéro ?"):
            cursor.execute("UPDATE utilisateurs SET a_vote=0")
            cursor.execute("UPDATE candidats SET votes=0")
            conn.commit()
            messagebox.showinfo("Succès", "Votes réinitialisés.")

    def _refresh_lists(self):
        for w in self.eleve_list.winfo_children():
            w.destroy()
        cursor.execute("SELECT identifiant, a_vote FROM utilisateurs ORDER BY identifiant")
        for ident, voted in cursor.fetchall():
            row = tk.Frame(self.eleve_list, bg=WHITE)
            row.pack(fill="x", pady=2)
            status = tk.Label(row, text="✔" if voted else "○",
                font=("Segoe UI", 10), bg=WHITE, fg=SUCCESS if voted else TEXT2, width=2)
            status.pack(side="left")
            tk.Label(row, text=ident, font=("Segoe UI", 10), bg=WHITE, fg=TEXT,
                anchor="w").pack(side="left", fill="x", expand=True)
            btn_qr = tk.Button(row, text="QR", font=("Segoe UI", 8),
                bg="#E6F1FB", fg=PRIMARY, relief="flat", cursor="hand2",
                padx=4, pady=2,
                command=lambda i=ident: self._regen_qr(i))
            btn_qr.pack(side="left", padx=2)
            btn_del = tk.Button(row, text="✕", font=("Segoe UI", 8),
                bg="#FEE2E2", fg=DANGER, relief="flat", cursor="hand2",
                padx=4, pady=2,
                command=lambda i=ident: self._supprimer_eleve(i))
            btn_del.pack(side="left")

        for w in self.cand_list.winfo_children():
            w.destroy()
        cursor.execute("SELECT nom, votes FROM candidats ORDER BY votes DESC")
        for nom, votes in cursor.fetchall():
            row = tk.Frame(self.cand_list, bg=WHITE)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=f"🏷 {nom}", font=("Segoe UI", 10), bg=WHITE, fg=TEXT,
                anchor="w").pack(side="left", fill="x", expand=True)
            tk.Label(row, text=f"{votes}v", font=("Segoe UI", 9, "bold"),
                bg="#E6F1FB", fg=PRIMARY, padx=6, pady=2).pack(side="left", padx=4)
            btn_del = tk.Button(row, text="✕", font=("Segoe UI", 8),
                bg="#FEE2E2", fg=DANGER, relief="flat", cursor="hand2",
                padx=4, pady=2,
                command=lambda n=nom: self._supprimer_candidat(n))
            btn_del.pack(side="left")

        for w in self.inscr_list.winfo_children():
            w.destroy()
        cursor.execute("""SELECT email, nom, prenom, identifiant, verifie
                           FROM inscriptions ORDER BY verifie DESC, email""")
        rows = cursor.fetchall()
        if not rows:
            label(self.inscr_list, "Aucune inscription pour le moment.", 10, TEXT2).pack(pady=10)
        for email, nom, prenom, ident, verifie in rows:
            row = tk.Frame(self.inscr_list, bg=WHITE)
            row.pack(fill="x", pady=2)
            status = tk.Label(row, text="✔" if verifie else "⏳",
                font=("Segoe UI", 10), bg=WHITE,
                fg=SUCCESS if verifie else GOLD, width=2)
            status.pack(side="left")
            texte = f"{prenom} {nom}  •  {email}"
            if ident:
                texte += f"  →  {ident}"
            tk.Label(row, text=texte, font=("Segoe UI", 10), bg=WHITE, fg=TEXT,
                anchor="w").pack(side="left", fill="x", expand=True)
            btn_del = tk.Button(row, text="✕", font=("Segoe UI", 8),
                bg="#FEE2E2", fg=DANGER, relief="flat", cursor="hand2",
                padx=4, pady=2,
                command=lambda e=email: self._supprimer_inscription(e))
            btn_del.pack(side="left")

    def _regen_qr(self, ident):
        path = creer_qr(ident)
        self._show_qr(path, ident)

    def _logout(self):
        if hasattr(self, "admin_frame"):
            self.admin_frame.destroy()
        self.logged_in = False
        self.pwd_var.set("")
        self.gate_msg.config(text="")
        self.gate.pack(expand=True)


# ─── PANEL QR CODE ───────────────────────────────────────────────
class PanelQRCode(tk.Frame):
    """Onglet QR Code — pointe directement vers l'application web locale."""

    URL_APP = "file:///C:/Users/yanne/Downloads/index_1.html"

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self._pil_img  = None
        self.qr_photo  = None
        self._build()

    def _build(self):
        wrapper = tk.Frame(self, bg=BG)
        wrapper.pack(expand=True)

        c = card(wrapper)
        c.pack(pady=10)
        inner = tk.Frame(c, bg=WHITE)
        inner.pack(padx=40, pady=30)

        tk.Label(inner, text="📱", font=("Segoe UI", 32), bg=WHITE, fg=PRIMARY).pack()
        label(inner, "QR Code de l'application", 14, bold=True).pack(pady=(4, 2))
        label(inner, "Scannez ce code avec votre téléphone pour ouvrir l'app", 10, TEXT2).pack()

        tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", pady=14)

        # ── Génère et affiche le QR ──────────────────────────────
        try:
            qr = qrcode.QRCode(version=2, box_size=7, border=3,
                error_correction=qrcode.constants.ERROR_CORRECT_M)
            qr.add_data(self.URL_APP)
            qr.make(fit=True)
            qr_img = qr.make_image(fill_color=PRIMARY, back_color="white")
            self._pil_img = qr_img

            buf = io.BytesIO()
            qr_img.save(buf, format="PNG")
            buf.seek(0)
            pil = Image.open(buf).resize((220, 220), Image.LANCZOS)
            self.qr_photo = ImageTk.PhotoImage(pil)

            qr_lbl = tk.Label(inner, image=self.qr_photo, bg=WHITE)
            qr_lbl.image = self.qr_photo
            qr_lbl.pack(pady=(0, 6))
            label(inner, "⬆  Scannez ce QR avec votre téléphone", 9, TEXT2).pack()

        except Exception as e:
            label(inner, f"Erreur génération QR : {e}", 10, DANGER).pack()

        tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", pady=14)

        # ── URL cliquable ────────────────────────────────────────
        url_frame = tk.Frame(inner, bg="#EFF6FF",
                             highlightthickness=1, highlightbackground=PRIMARY)
        url_frame.pack(fill="x", pady=(0, 12))
        url_inner = tk.Frame(url_frame, bg="#EFF6FF")
        url_inner.pack(padx=12, pady=8)
        label(url_inner, "URL de l'application :", 9, TEXT2).pack(anchor="w")
        url_lbl = tk.Label(url_inner, text=self.URL_APP,
                           font=("Segoe UI", 9, "bold"), bg="#EFF6FF", fg=PRIMARY,
                           cursor="hand2", wraplength=340, justify="left")
        url_lbl.pack(anchor="w")
        url_lbl.bind("<Button-1>", lambda e: self._ouvrir_url())

        btn(inner, "🔗  Ouvrir dans le navigateur", self._ouvrir_url, PRIMARY).pack(pady=(0, 6))
        btn(inner, "💾  Sauvegarder le QR code", self._sauvegarder, BORDER, TEXT).pack()

        self.msg = label(inner, "", 10, TEXT2)
        self.msg.pack(pady=(8, 0))

    def _ouvrir_url(self):
        import webbrowser
        webbrowser.open(self.URL_APP)

    def _sauvegarder(self):
        try:
            chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qr_application.png")
            self._pil_img.save(chemin)
            self.msg.config(text=f"✔  Sauvegardé : {chemin}", fg=SUCCESS)
        except Exception as e:
            self.msg.config(text=f"✖  Erreur : {e}", fg=DANGER)


if __name__ == "__main__":
    app = App()
    app.mainloop()
    conn.close()
