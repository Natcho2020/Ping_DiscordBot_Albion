# bot_actividad.py - RAILWAY - Lee mensajes del bot de Pings, no comparte archivos
import discord
from discord.ext import commands, tasks
import os, json, re
from datetime import datetime, time
import pytz

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0"))
CANAL_GENERAL_ID = int(os.getenv("CANAL_GENERAL_ID", "0"))
ID_BOT_PINGS = int(os.getenv("ID_BOT_PINGS", "0"))  # <-- ID del bot de Render, ponlo en Railway Variables
TZ = pytz.timezone("America/Santiago")
DATA_FILE = "actividad.json"
CANAL_RANKING_NOMBRE = "🏆-ranking"

intents = discord.Intents.default()
intents.message_content = True; intents.members = True; intents.voice_states = True; intents.reactions = True
bot = commands.Bot(command_prefix="/", intents=intents)

PUNTOS = {"mensaje": 1, "voz_activo_min": 3, "voz_muteado_min": 1, "anotarse_ping": 10, "crear_ping": 20, "reaccion_ping": 2}
def puntos_por_prioridad(p): return {1:10, 2:25, 3:50, 4:100, 5:200}[p]

LOGROS = [
    ("primer_paso","Primer Paso","✨",1,"Mandó su primer mensaje","Mandó su primer mensaje, bienvenido"),
    ("conversador","Conversador","💬",2,"50 mensajes","50 mensajes, ya no se calla"),
    ("charlatan","Charlatán","🗣️",3,"200 mensajes","200 mensajes, habla más que todos"),
    ("leyenda_chat","Leyenda del Chat","👑",5,"500 mensajes","500 mensajes, el dueño del chat"),
    ("miembro_activo","Miembro Activo","✅",1,"1 hora en voz activa","1 hora en voz activa, ya es parte de la comunidad"),
    ("alma_canal","Alma del Canal","🎤",2,"5 horas en voz","5 horas en voz, siempre está"),
    ("voz_pueblo","Voz del Pueblo","🔊",3,"20 horas en voz","20 horas en voz, vive acá"),
    ("insomne","Insomne","🌙",4,"3h voz 00:00-05:00","3 horas en voz de madrugada, ¿duermes?"),
    ("convocador","Convocador","📣",1,"Creó su primer ping","Creó su primer ping, el que inicia todo"),
    ("lider_grupo","Líder de Grupo","🛡️",2,"3 pings creados","3 pings creados, ya lidera"),
    ("maratonista","Maratonista","🏃",3,"10 pings creados","10 pings creados, no para"),
    ("comandante","Comandante","🔴",5,"20 pings creados","20 pings creados, el jefe"),
    ("leyenda_convocador","Leyenda Convocador","🎤👑",4,"20 pings creados","20 pings creados, leyenda de convocar"),
    ("ping_lleno","Ping Lleno","🎯",4,"Llenó un ping","Llenó un ping completo, cupo lleno"),
    ("ping_perfecto","Ping Perfecto","✨",4,"Ping lleno + asistencia","Ping lleno y todos asistieron, perfecto"),
    ("ayudante","Ayudante","🤝",2,"3 anotaciones","Se anotó a 3 pings, siempre apoya"),
    ("siempre_presente","Siempre Presente","📌",3,"10 anotaciones","Se anotó a 10 pings, nunca falta"),
    ("veterano","Veterano de Mazmorra","🎖️",3,"20 anotaciones","Se anotó a 20 pings, veterano de guerra"),
    ("sanador","Sanador","💚",2,"3 veces healer","3 veces healer, nos mantiene vivos"),
    ("corazon_sanador","Corazón Sanador","💖",3,"10 veces healer","10 veces healer, corazón del equipo"),
    ("angel_guardian","Ángel Guardián","👼",4,"20 veces healer","20 veces healer, un ángel"),
    ("dps","DPS","⚔️",2,"3 veces DPS","3 veces DPS, a pegar se ha dicho"),
    ("alma_dps","Alma DPS","💥",3,"10 veces DPS","10 veces DPS, daño puro"),
    ("asesino","Asesino","🗡️",4,"20 veces DPS","20 veces DPS, eres una máquina"),
    ("tanque_fiel","Tanque Fiel","🛡️",2,"3 veces tanque","3 veces tanque, siempre al frente"),
    ("tanque_corazon","Tanque de Corazón","🧱",3,"10 veces tanque","10 veces tanque, muro con corazón"),
    ("tanque_acero","Tanque de Acero","🏰",4,"20 veces tanque","20 veces tanque, muro total"),
    ("trio_hierro","Trío de Hierro","🔗",3,"Tanque+Healer+DPS","Fue tanque, healer y DPS, completo"),
    ("comodin","El Comodín","🃏",3,"3 veces cada rol","3 veces cada rol, sirve para todo"),
    ("todo_terreno","Todo Terreno","🌍",3,"3 veces cada rol","3 veces cada rol, todoterreno"),
    ("equilibrado","El Equilibrado","⚖️",4,"10 veces cada rol","10 veces cada rol, perfecto equilibrio"),
    ("asistencia_perfecta","Asistencia Perfecta","✅",4,"5 pings seguidos","Asistió a 5 pings seguidos sin faltar"),
    ("sin_fallas","Sin Fallas","🏅",4,"10 pings sin faltar","10 pings sin faltar a ninguno, impecable"),
    ("ultimo_cupo","Último Cupo","🏆",3,"Último cupo","Se anotó al último cupo, justo a tiempo"),
    ("leyenda_total","Leyenda Total","💎",5,"4 roles únicos","4 roles únicos, el más difícil del servidor"),
    ("soporte","Soporte","🆘",2,"Ayudó con soporte","Ayudó con soporte, gracias por apoyar"),
    ("creador","Creador","🎨",2,"Creó contenido","Creó contenido para la comunidad"),
    ("muerto","Muerto","💀",5,"7 días inactivo","Lleva 7 días sin actividad"),
    ("revivido","Revivido","💀",2,"Volvió de Muerto","Volvió después de estar Muerto"),
]
LOGROS_DICT = {l[0]: l for l in LOGROS}
ROL_MUERTO = "Muerto"; ROL_TOP_SEMANAL = "👑 Top Semanal"; ROL_CAMPEON_MES = "🏆 Campeón del Mes"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {"users": {}, "history": []}
def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
data = load_data()
def get_user(uid):
    uid = str(uid)
    if uid not in data["users"]:
        data["users"][uid] = {"mensajes":0,"voz_min_activo":0,"voz_min_mute":0,"voz_madrugada_min":0,"pings_creados":0,"pings_anotados":0,"rol_tanque":0,"rol_healer":0,"rol_dps":0,"rol_soporte":0,"logros":[],"puntos_semana":0,"puntos_mes":0,"puntos_dia":0,"ultima_actividad":datetime.now(TZ).isoformat(),"nombre_base":"","asistencia_racha":0,"asistencia_total":0,"dias_activo_semana":[],"roles_guardados":[]}
    return data["users"][uid]
def add_puntos(uid, pts):
    u = get_user(uid); u["puntos_dia"] += pts; u["puntos_semana"] += pts; u["puntos_mes"] += pts; u["ultima_actividad"] = datetime.now(TZ).isoformat()
def top3_logros(uid):
    u = get_user(uid)
    logros = [LOGROS_DICT[l] for l in u["logros"] if l in LOGROS_DICT and l not in ("muerto","revivido")]
    logros.sort(key=lambda x: x[3], reverse=True)
    return logros[:3]
async def actualizar_apodo(member):
    try:
        if member.guild_permissions.administrator and member.id == member.guild.owner_id: return
        u = get_user(member.id)
        base = u.get("nombre_base") or member.display_name
        for l in LOGROS_DICT.values(): base = base.replace(l[2], "").strip()
        if not base: base = member.name
        u["nombre_base"] = base
        top3 = top3_logros(member.id)
        emojis = " ".join([l[2] for l in top3])
        nuevo = f"{base} {emojis}".strip() if emojis else base
        if len(nuevo) > 32: nuevo = nuevo[:32].strip()
        if member.display_name != nuevo: await member.edit(nick=nuevo, reason="Top 3 logros")
    except Exception as e: print(f"Error apodo {member}: {e}")
async def dar_logro(member, logro_id, canal_general):
    u = get_user(member.id)
    if logro_id in u["logros"]: return False
    if "muerto" in u["logros"] and logro_id != "revivido": return False
    logro = LOGROS_DICT[logro_id]
    pts = puntos_por_prioridad(logro[3])
    u["logros"].append(logro_id); add_puntos(member.id, pts); save_data()
    if canal_general:
        if logro_id == "leyenda_total":
            msg = f"💎 **¡¡¡LEYENDA TOTAL!!!**\n{member.mention} acaba de sacar el logro más difícil del servidor\n{logro[2]} **{logro[1]}** - {logro[5]}\n+{pts} pts · Tu apodo ahora es con 💎\n¡Todos a felicitarlo! 👏"
        elif logro_id == "muerto":
            msg = f"⚰️ **{member.mention} se convirtió en Muerto**\nLleva 7 días sin actividad... ¿Alguien lo revive?\nTus roles se pausan hasta que vuelvas."
        elif logro_id == "revivido":
            msg = f"💀 **{member.mention} revivió**\n¡Volvió de entre los muertos! Bienvenido de vuelta, te devolvimos tus roles."
        elif logro[3] >= 4:
            msg = f"🔥 **¡WOOOW! ¡{member.mention} sacó un logro difícil!**\n{logro[2]} **{logro[1]}** - {logro[5]}\n+{pts} pts · Ya tienes {len(u['logros'])} logros"
        elif logro_id == "primer_paso":
            msg = f"👋 **¡Primer logro de {member.mention}!**\n{logro[2]} **{logro[1]}** - {logro[5]}\n+{pts} pts · Bienvenido a la comunidad, ¡a seguir sumando!"
        else:
            msg = f"🎉 **¡{member.mention} sacó un logro!**\n{logro[2]} **{logro[1]}** - {logro[5]}\n+{pts} pts · Ya tienes {len(u['logros'])} logros"
        await canal_general.send(msg)
    await actualizar_apodo(member)
    return True
async def check_logros(member, canal_general):
    u = get_user(member.id)
    if u["mensajes"] >= 1: await dar_logro(member, "primer_paso", canal_general)
    if u["mensajes"] >= 50: await dar_logro(member, "conversador", canal_general)
    if u["mensajes"] >= 200: await dar_logro(member, "charlatan", canal_general)
    if u["mensajes"] >= 500: await dar_logro(member, "leyenda_chat", canal_general)
    if u["voz_min_activo"] >= 60: await dar_logro(member, "miembro_activo", canal_general)
    if u["voz_min_activo"] >= 300: await dar_logro(member, "alma_canal", canal_general)
    if u["voz_min_activo"] >= 1200: await dar_logro(member, "voz_pueblo", canal_general)
    if u["voz_madrugada_min"] >= 180: await dar_logro(member, "insomne", canal_general)
    if u["pings_creados"] >= 1: await dar_logro(member, "convocador", canal_general)
    if u["pings_creados"] >= 3: await dar_logro(member, "lider_grupo", canal_general)
    if u["pings_creados"] >= 10: await dar_logro(member, "maratonista", canal_general)
    if u["pings_creados"] >= 20:
        await dar_logro(member, "comandante", canal_general); await dar_logro(member, "leyenda_convocador", canal_general)
    if u["pings_anotados"] >= 3: await dar_logro(member, "ayudante", canal_general)
    if u["pings_anotados"] >= 10: await dar_logro(member, "siempre_presente", canal_general)
    if u["pings_anotados"] >= 20: await dar_logro(member, "veterano", canal_general)
    if u["rol_tanque"] >= 3: await dar_logro(member, "tanque_fiel", canal_general)
    if u["rol_tanque"] >= 10: await dar_logro(member, "tanque_corazon", canal_general)
    if u["rol_tanque"] >= 20: await dar_logro(member, "tanque_acero", canal_general)
    if u["rol_healer"] >= 3: await dar_logro(member, "sanador", canal_general)
    if u["rol_healer"] >= 10: await dar_logro(member, "corazon_sanador", canal_general)
    if u["rol_healer"] >= 20: await dar_logro(member, "angel_guardian", canal_general)
    if u["rol_dps"] >= 3: await dar_logro(member, "dps", canal_general)
    if u["rol_dps"] >= 10: await dar_logro(member, "alma_dps", canal_general)
    if u["rol_dps"] >= 20: await dar_logro(member, "asesino", canal_general)
    if u["rol_tanque"] >= 1 and u["rol_healer"] >= 1 and u["rol_dps"] >= 1: await dar_logro(member, "trio_hierro", canal_general)
    if u["rol_tanque"] >= 3 and u["rol_healer"] >= 3 and u["rol_dps"] >= 3:
        await dar_logro(member, "comodin", canal_general); await dar_logro(member, "todo_terreno", canal_general)
    if u["rol_tanque"] >= 10 and u["rol_healer"] >= 10 and u["rol_dps"] >= 10: await dar_logro(member, "equilibrado", canal_general)
    if u["asistencia_racha"] >= 5: await dar_logro(member, "asistencia_perfecta", canal_general)
    if u["asistencia_total"] >= 10: await dar_logro(member, "sin_fallas", canal_general)

# --- PARSING BOT PINGS (separados) ---
def extraer_id(texto):
    m = re.findall(r"<@!?(\d+)>", texto)
    return int(m[0]) if m else None
def base_rol(rol_slot):
    r = rol_slot.strip().lower()
    if r.startswith("tanque"): return "tanque"
    if r.startswith("healer"): return "healer"
    if r.startswith("dps"): return "dps"
    if r.startswith("soporte"): return "soporte"
    return None

async def actividad_anotacion(member, rol_slot, rol_viejo_slot=None):
    # Si es cambio, no suma pings_anotados de nuevo, solo mueve el contador
    u = get_user(member.id)
    canal = bot.get_channel(CANAL_GENERAL_ID)
    if rol_viejo_slot:
        viejo = base_rol(rol_viejo_slot); nuevo = base_rol(rol_slot)
        if viejo == nuevo: return
        if viejo == "tanque": u["rol_tanque"] = max(0, u["rol_tanque"]-1)
        if viejo == "healer": u["rol_healer"] = max(0, u["rol_healer"]-1)
        if viejo == "dps": u["rol_dps"] = max(0, u["rol_dps"]-1)
        if viejo == "soporte": u["rol_soporte"] = max(0, u["rol_soporte"]-1)
        # Sumar nuevo sin puntos extra por cambio
        if nuevo == "tanque": u["rol_tanque"] += 1
        if nuevo == "healer": u["rol_healer"] += 1
        if nuevo == "dps": u["rol_dps"] += 1
        if nuevo == "soporte": u["rol_soporte"] += 1
        save_data(); await check_logros(member, canal); return
    # Anotación nueva
    u["pings_anotados"] += 1; add_puntos(member.id, PUNTOS["anotarse_ping"])
    b = base_rol(rol_slot)
    if b == "tanque": u["rol_tanque"] += 1
    if b == "healer": u["rol_healer"] += 1
    if b == "dps": u["rol_dps"] += 1
    if b == "soporte": u["rol_soporte"] += 1
    save_data(); await check_logros(member, canal)

async def actividad_ping_creado(member):
    u = get_user(member.id); u["pings_creados"] += 1; add_puntos(member.id, PUNTOS["crear_ping"])
    canal = bot.get_channel(CANAL_GENERAL_ID); save_data(); await check_logros(member, canal)

async def actividad_ping_completo(ultimo_member, creador_member=None):
    canal = bot.get_channel(CANAL_GENERAL_ID)
    if ultimo_member:
        await dar_logro(ultimo_member, "ping_lleno", canal)
        await dar_logro(ultimo_member, "ultimo_cupo", canal)

@bot.event
async def on_ready():
    print(f"Bot Actividad listo {bot.user}", flush=True)
    ranking_diario.start(); check_muertos.start(); voz_loop.start()

@bot.event
async def on_message(message):
    if message.guild is None: return
    # --- MENSAJES DEL BOT DE PINGS (Render) ---
    if message.author.id == ID_BOT_PINGS:
        contenido = message.content or ""
        # PING_CREADO
        if "PING_CREADO" in contenido:
            uid = extraer_id(contenido)
            if uid:
                m = message.guild.get_member(uid) or await message.guild.fetch_member(uid)
                if m: await actividad_ping_creado(m)
            return
        # PING_COMPLETO
        if "PING_COMPLETO" in contenido:
            # Ultimo: <@id> es el segundo mention
            ids = re.findall(r"<@!?(\d+)>", contenido)
            if len(ids) >= 2:
                uid_ultimo = int(ids[-1])
                m = message.guild.get_member(uid_ultimo) or await message.guild.fetch_member(uid_ultimo)
                if m: await actividad_ping_completo(m)
            return
        # Se apuntó como
        if "se apuntó como" in contenido:
            uid = extraer_id(contenido)
            # "se apuntó como Tanque 1 ✅"
            mm = re.search(r"se apuntó como (.+?) ✅", contenido)
            if uid and mm:
                m = message.guild.get_member(uid) or await message.guild.fetch_member(uid)
                if m: await actividad_anotacion(m, mm.group(1).strip())
            return
        # Cambió de rol
        if "cambió de" in contenido:
            uid = extraer_id(contenido)
            mm = re.search(r"cambió de (.+?) a (.+?) 🔄", contenido)
            if uid and mm:
                m = message.guild.get_member(uid) or await message.guild.fetch_member(uid)
                if m: await actividad_anotacion(m, mm.group(2).strip(), rol_viejo_slot=mm.group(1).strip())
            return
        # Canceló
        if "canceló su inscripción como" in contenido:
            uid = extraer_id(contenido)
            mm = re.search(r"canceló su inscripción como (.+?) ❌", contenido)
            if uid and mm:
                u = get_user(uid); b = base_rol(mm.group(1).strip())
                if b == "tanque": u["rol_tanque"] = max(0, u["rol_tanque"]-1)
                if b == "healer": u["rol_healer"] = max(0, u["rol_healer"]-1)
                if b == "dps": u["rol_dps"] = max(0, u["rol_dps"]-1)
                if b == "soporte": u["rol_soporte"] = max(0, u["rol_soporte"]-1)
                u["pings_anotados"] = max(0, u["pings_anotados"]-1)
                save_data()
            return
        return
    if message.author.bot: return
    u = get_user(message.author.id)
    u["mensajes"] += 1; add_puntos(message.author.id, PUNTOS["mensaje"])
    if "muerto" in u["logros"]:
        u["logros"].remove("muerto")
        canal = bot.get_channel(CANAL_GENERAL_ID)
        await dar_logro(message.author, "revivido", canal)
    canal_general = bot.get_channel(CANAL_GENERAL_ID)
    await check_logros(message.author, canal_general)
    save_data()
    await bot.process_commands(message)

@tasks.loop(minutes=1)
async def voz_loop():
    for guild in bot.guilds:
        for vc in guild.voice_channels:
            for member in vc.members:
                if member.bot: continue
                u = get_user(member.id)
                if member.voice.self_mute or member.voice.mute or member.voice.self_deaf or member.voice.deaf:
                    add_puntos(member.id, PUNTOS["voz_muteado_min"]); u["voz_min_mute"] += 1
                else:
                    add_puntos(member.id, PUNTOS["voz_activo_min"]); u["voz_min_activo"] += 1
                    ahora = datetime.now(TZ)
                    if 0 <= ahora.hour < 5: u["voz_madrugada_min"] += 1
                u["ultima_actividad"] = datetime.now(TZ).isoformat()
                canal = bot.get_channel(CANAL_GENERAL_ID)
                await check_logros(member, canal)
    save_data()
@tasks.loop(hours=1)
async def check_muertos():
    ahora = datetime.now(TZ)
    for guild in bot.guilds:
        canal = bot.get_channel(CANAL_GENERAL_ID)
        rol_muerto = discord.utils.get(guild.roles, name=ROL_MUERTO)
        for member in guild.members:
            if member.bot: continue
            u = get_user(member.id)
            if "muerto" in u["logros"]: continue
            try: ultima = datetime.fromisoformat(u["ultima_actividad"])
            except: continue
            if (ahora - ultima).days >= 7:
                await dar_logro(member, "muerto", canal)
                if rol_muerto:
                    roles_quitar = [r for r in member.roles if r.name != "@everyone" and r.name != ROL_MUERTO]
                    u["roles_guardados"] = [r.id for r in roles_quitar]
                    try:
                        await member.remove_roles(*roles_quitar, reason="Muerto"); await member.add_roles(rol_muerto, reason="Muerto")
                    except: pass
                save_data()
async def get_canal_ranking(guild):
    canal = discord.utils.get(guild.text_channels, name=CANAL_RANKING_NOMBRE)
    if not canal:
        overwrites = {guild.default_role: discord.PermissionOverwrite(send_messages=False), guild.me: discord.PermissionOverwrite(send_messages=True)}
        canal = await guild.create_text_channel(CANAL_RANKING_NOMBRE, overwrites=overwrites, reason="Canal de Ranking")
    return canal
def top_por(campo, limite=10):
    lista = [(uid, u.get(campo,0), u) for uid, u in data["users"].items()]
    lista.sort(key=lambda x: x[1], reverse=True)
    return lista[:limite]
@tasks.loop(time=time(hour=22, minute=0, tzinfo=TZ))
async def ranking_diario():
    for guild in bot.guilds:
        canal = await get_canal_ranking(guild)
        ahora = datetime.now(TZ)
        if ahora.day == 1: await enviar_mensual(guild, canal)
        elif ahora.weekday() == 6: await enviar_semanal(guild, canal)
        else: await enviar_diario(guild, canal)
async def enviar_diario(guild, canal):
    ahora = datetime.now(TZ)
    top = top_por("puntos_dia", 5)
    lines = [f"📊 **RANKING DEL DÍA - {ahora.strftime('%A %d %b')}**\n"]
    medallas = ["🥇","🥈","🥉","4.","5."]
    for i, (uid, pts, u) in enumerate(top):
        member = guild.get_member(int(uid)); nombre = member.display_name if member else f"User {uid}"
        lines.append(f"{medallas[i]} **{i+1}. {nombre}** - {pts} pts\n▸ {u['mensajes']} mensajes · {u['voz_min_activo']} min voz · {u['pings_anotados']} pings")
    if top: lines.append(f"\n🔥 El que más subió hoy: **{guild.get_member(int(top[0][0])).display_name if guild.get_member(int(top[0][0])) else 'Nadie'}**")
    lines.append(f"\nTe quedan días para el Top Semanal. ¡Vamos!")
    await canal.send("\n".join(lines))
    for u in data["users"].values(): u["puntos_dia"] = 0
    save_data()
async def enviar_semanal(guild, canal):
    ahora = datetime.now(TZ)
    top = top_por("puntos_semana", 3)
    lines = [f"🏆 **TOP SEMANAL - Semana {ahora.strftime('%U')} - {ahora.strftime('%d %b')}**\n"]
    medallas = ["🥇","🥈","🥉"]
    for i, (uid, pts, u) in enumerate(top):
        member = guild.get_member(int(uid)); nombre = member.display_name if member else f"User {uid}"
        extra = "\n🎁 Premio Sorpresa + rol `👑 Top Semanal`" if i == 0 else ""
        lines.append(f"{medallas[i]} **{i+1}. {nombre}** - {pts} pts\n▸ {u['mensajes']} mensajes · {u['voz_min_activo']//60}h voz · {u['pings_anotados']} pings{extra}")
    lines.append(f"\nLos puntos semanales se resetean ahora. ¡Nueva semana, todos de 0!")
    await canal.send("\n".join(lines))
    rol_top = discord.utils.get(guild.roles, name=ROL_TOP_SEMANAL)
    if not rol_top: rol_top = await guild.create_role(name=ROL_TOP_SEMANAL, colour=discord.Colour.gold())
    for m in rol_top.members:
        try: await m.remove_roles(rol_top)
        except: pass
    if top:
        ganador = guild.get_member(int(top[0][0]))
        if ganador:
            try: await ganador.add_roles(rol_top)
            except: pass
    for u in data["users"].values(): u["puntos_semana"] = 0; u["dias_activo_semana"] = []
    save_data()
async def enviar_mensual(guild, canal):
    ahora = datetime.now(TZ)
    top = top_por("puntos_mes", 3)
    lines = [f"👑 **TOP MENSUAL - {ahora.strftime('%B %Y')}**\n"]
    medallas = ["🥇","🥈","🥉"]
    for i, (uid, pts, u) in enumerate(top):
        member = guild.get_member(int(uid)); nombre = member.display_name if member else f"User {uid}"
        extra = "\n🎁 Premio Sorpresa + rol `🏆 Campeón del Mes`" if i == 0 else ""
        lines.append(f"{medallas[i]} **{i+1}. {nombre}** - {pts} pts\n▸ {u['mensajes']} mensajes · {u['voz_min_activo']//60}h voz · {u['pings_anotados']} pings · {len(u['logros'])} logros{extra}")
    lines.append(f"\nLos puntos mensuales se resetean ahora. ¡Nuevo mes, todos de 0!\nTu historial de logros NO se borra, solo los puntos.")
    await canal.send("\n".join(lines))
    rol_campeon = discord.utils.get(guild.roles, name=ROL_CAMPEON_MES)
    if not rol_campeon: rol_campeon = await guild.create_role(name=ROL_CAMPEON_MES, colour=discord.Colour.gold())
    for m in rol_campeon.members:
        try: await m.remove_roles(rol_campeon)
        except: pass
    if top:
        ganador = guild.get_member(int(top[0][0]))
        if ganador:
            try: await ganador.add_roles(rol_campeon)
            except: pass
    for u in data["users"].values(): u["puntos_mes"] = 0
    save_data()
@bot.command(name="perfil")
async def perfil(ctx, member: discord.Member = None):
    member = member or ctx.author; u = get_user(member.id)
    logros_txt = ", ".join([f"{LOGROS_DICT[l][2]} {LOGROS_DICT[l][1]}" for l in u["logros"]]) or "Sin logros aún"
    embed = discord.Embed(title=f"Perfil de {member.display_name}", color=discord.Colour.blue())
    embed.add_field(name="Logros", value=logros_txt[:1000], inline=False)
    embed.add_field(name="Puntos Semana", value=str(u["puntos_semana"]), inline=True)
    embed.add_field(name="Puntos Mes", value=str(u["puntos_mes"]), inline=True)
    embed.add_field(name="Mensajes", value=str(u["mensajes"]), inline=True)
    embed.add_field(name="Voz Activa", value=f"{u['voz_min_activo']//60}h {u['voz_min_activo']%60}m", inline=True)
    await ctx.send(embed=embed)
@bot.command(name="ranking")
async def ranking_cmd(ctx):
    top = top_por("puntos_mes", 10)
    lines = ["🏆 **RANKING MENSUAL - Top 10**\n"]
    for i, (uid, pts, u) in enumerate(top):
        member = ctx.guild.get_member(int(uid)); nombre = member.display_name if member else f"User {uid}"
        lines.append(f"{i+1}. {nombre} - {pts} pts - {len(u['logros'])} logros")
    await ctx.send("\n".join(lines))
@bot.command(name="logros")
async def logros_cmd(ctx):
    txt = "📜 **Lista de Logros**\n"
    for l in LOGROS:
        pts = puntos_por_prioridad(l[3]); txt += f"{l[2]} {l[1]} - {l[4]} - +{pts} pts\n"
    await ctx.send(txt[:1900])

bot.run(TOKEN)
