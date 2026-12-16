# main.py - Bot Pings Albion - RENDER
import discord
from discord.ext import commands, tasks
import os, json, re
from datetime import datetime, timezone, timedelta
from threading import Thread
from flask import Flask

pings_db = {}
ping_data = {}
compos_db = {}
PINGS_DB_PATH = "pings.json"
COMPOS_DB_PATH = "compos.json"

app_flask = Flask(__name__)
@app_flask.route('/')
def home():
    return "Bot Albion - ONLINE - Pings guardados: " + str(len(pings_db))
def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host="0.0.0.0", port=port)

intents = discord.Intents.default()
intents.message_content = True
actividades = ["Dorados","Roaming","Buffo-Ava","Arenas","Gankeo","Estatica","Masmorra Grupal","Rastreo","Campamentos Grupales"]
MAX_ACTIVIDADES = 15
ICONS = {"Tanque":"🛡️","Healer":"💚","Dps":"⚔️","Soporte":"🔮"}
def get_icon(role_name):
    for k,v in ICONS.items():
        if role_name.startswith(k):
            return v
    return "▫️"

PREMIO_ACTIVIDAD = {
    "Masmorra Grupal": "💰 ~400k silver | ⭐ ~1M fama / hora",
    "Estatica": "💰 ~500k silver | ⭐ ~2M fama / hora",
    "Campamentos Grupales": "💰 ~600k silver | ⭐ ~1.5M fama / hora + Cofre del campamento",
    "Dorados": "💰 ~800k silver | ⭐ ~1.5M fama / hora - Cofres Dorados Ava T6/T8",
    "Roaming": "💰 ~700k silver | ⭐ ~2M fama / hora",
    "Gankeo": "💰 Hasta 2M si hay kill | ⭐ Fama por PvP",
    "Rastreo": "💰 1M - 1.5M / hora | ⭐ ~3M fama / hora",
    "Buffo-Ava": "⭐ Ascension: +10% Fama x 7 días | 💰 0 silver, pura fama",
    "Arenas": "🏆 Puntos para el Ranking | ⭐ Fama por PvP",
}

MENSAJE_COMPLETO_DEFECTO = "@everyone ✅ **¡PING COMPLETO!**\n⚔️ **{actividad}** - {fecha} {hora} UTC\n👥 Compo completa ({ocupados}/{total})\n{ultimo} completó el ping como último cupo 🎟️\n📌 PING_COMPLETO | Creador: {creador}\n¡A prepararse, nos vemos en juego!"
MENSAJE_FALTA_DEFECTO = "⏳ **¡Falta poco para partir!**\n⚔️ **{actividad}** - {fecha} {hora} UTC\n{social}👥 Vamos {ocupados}/{total} - **Falta {falta} para partir con {actividad}, favor anotarse** 🙏\n🎁 **Premio: {premio}** - No te quedes fuera 👀\n📌 Anótense acá: {link}\n📌 PING_FALTAN_POCOS | Faltan: {falta}"
MENSAJE_20MIN_DEFECTO = "⏰ **¡Quedan 20 min para partir!**\n⚔️ **{actividad}** - {fecha} {hora} UTC\n{social}👥 Vamos {ocupados}/{total} - **Falta {falta} para partir con {actividad}, favor anotarse** 🙏\n🎁 **Premio: {premio}** - No te quedes fuera 👀\n📌 Anótense acá: {link}\n📌 PING_FALTAN_POCOS | Faltan: {falta}"
MENSAJE_5MIN_DEFECTO = "@everyone 🔥 **¡Últimos 5 min! Partimos igual, no se cancela**\n⚔️ **{actividad}** - {fecha} {hora} UTC\n{social}👥 Vamos {ocupados}/{total} - **Falta {falta} para partir con {actividad}, favor anotarse** 🙏\n🎁 **Premio: {premio}** - No te quedes fuera 👀\n📌 Anótense acá: {link}\n📌 PING_FALTAN_POCOS | Faltan: {falta}"

def load_pings():
    if not os.path.exists(PINGS_DB_PATH): return {}
    try:
        with open(PINGS_DB_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {mid: ping for mid, ping in data.items() if "weapons" in ping and "roles" in ping}
    except Exception as e:
        print(f"Error cargando pings: {e}", flush=True)
        return {}
def save_pings():
    try:
        with open(PINGS_DB_PATH, "w", encoding="utf-8") as f:
            json.dump(pings_db, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando: {e}", flush=True)

# --- COMPOSICIONES GUARDADAS ---
def load_compos():
    if not os.path.exists(COMPOS_DB_PATH): return {}
    try:
        with open(COMPOS_DB_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Formato: { "nombre": {"actividad": "...", "roles": [...], "weapons": [...], "cupos": 20, "creador": "..."} }
            return data if isinstance(data, dict) else {}
    except Exception as e:
        print(f"Error cargando compos: {e}", flush=True)
        return {}
def save_compos():
    try:
        with open(COMPOS_DB_PATH, "w", encoding="utf-8") as f:
            json.dump(compos_db, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando compos: {e}", flush=True)

def role_capacity(ping, role_name):
    return ping.get("roles", []).count(role_name)
def number_role_slots(roles):
    totals = {}
    for r in roles: totals[r] = totals.get(r, 0) + 1
    occ = {}
    numbered = []
    for r in roles:
        occ[r] = occ.get(r, 0) + 1
        numbered.append(f"{r} {occ[r]}" if totals[r] > 1 else r)
    return numbered
def build_main_embed(ping):
    regs = ping.get("registrations", {})
    role_to_user = {role: uid for uid, role in regs.items()}
    weapons = ping.get("weapons", [])
    roles = ping.get("roles", [])
    lines = []
    for i, role_slot in enumerate(roles):
        weapon = weapons[i] if i < len(weapons) else "—"
        role_text = f"{role_slot}" if weapon == "—" or not weapon.strip() else f"{role_slot}: {weapon}"
        user_id = role_to_user.get(role_slot)
        icon = get_icon(role_slot)
        lines.append(f"{icon} `{role_text}` <@{user_id}>" if user_id else f"{icon} `{role_text}`")
    compo_text = "\n".join(lines)
    embed = discord.Embed(title=f"⚔️ {ping['actividad'].upper()} - {ping['fecha']} {ping['hora']} UTC", description=f"**Compo ({len(regs)}/{len(roles)})**\n{compo_text}\n\n**Nota:** {ping.get('comentario','')}", color=0xD4A44A)
    embed.set_footer(text=f"Creador: {ping.get('creador','?')}")
    return embed
def build_roles_embed(user_id):
    data = ping_data[user_id]
    role_slots = number_role_slots(data["roles"])
    slots = ""
    for i in range(data["cupos"]):
        if i < len(data["roles"]):
            role = data["roles"][i]
            role_slot = role_slots[i]
            weapon = data["weapons"][i]
            if weapon == "—": slots += f"{ICONS.get(role,'')} `{role_slot}`\n"
            else: slots += f"{ICONS.get(role,'')} `{role_slot}: {weapon}`\n"
        else: slots += f"⬜ Slot {i+1} Vacío\n"
    return discord.Embed(title=f"👥 {data['actividad']} {len(data['roles'])}/{data['cupos']}", description=slots, color=0xD4A44A)
def build_mensaje_faltantes(ping, message_id):
    regs = ping.get("registrations", {})
    ocupados = list(regs.values())
    faltantes = []
    for r in ping.get("roles", []):
        if r in ocupados: ocupados.remove(r)
        else: faltantes.append(r)
    tipos_faltantes = []
    for f in faltantes:
        base = f.split(" ")[0]
        if base not in tipos_faltantes: tipos_faltantes.append(base)
    link = f"https://discord.com/channels/{ping.get('guild_id')}/{ping.get('channel_id')}/{message_id}"
    return faltantes, tipos_faltantes, link

def minutos_para_partir(ping):
    try:
        fecha_str = ping.get('fecha','').strip()
        hora_str = ping.get('hora','').strip()
        ahora = datetime.now(timezone.utc)
        dia, mes = map(int, fecha_str.split('/'))
        hh, mm = map(int, hora_str.split(':'))
        inicio = datetime(ahora.year, mes, dia, hh, mm, tzinfo=timezone.utc)
        if inicio < ahora - timedelta(hours=12):
            inicio = datetime(ahora.year + 1, mes, dia, hh, mm, tzinfo=timezone.utc)
        return (inicio - ahora).total_seconds() / 60
    except Exception as e:
        print(f"Error minutos_para_partir: {e}", flush=True)
        return None

def _formatear_mensaje(plantilla, ping, ocupados, total, falta_texto, premio, link, ultimo_usuario, social, titulo=""):
    try:
        return plantilla.format(
            actividad=ping['actividad'], fecha=ping['fecha'], hora=ping['hora'],
            ocupados=ocupados, total=total, falta=falta_texto, premio=premio,
            link=link, ultimo=getattr(ultimo_usuario, 'mention', ''),
            social=social, titulo=titulo, creador=ping.get('creador','?')
        )
    except Exception as e:
        print(f"Error formateando mensaje: {e}", flush=True)
        return plantilla

async def avisar_estado_ping(bot, ping, message_id, ultimo_usuario):
    if not ping.get("avisos_enabled", False):
        return
    try:
        canal_avisos_id = ping.get("avisos_channel_id") or ping.get("channel_id")
        channel = bot.get_channel(canal_avisos_id) or await bot.fetch_channel(canal_avisos_id)
        faltantes, tipos, link = build_mensaje_faltantes(ping, message_id)
        total = len(ping.get("roles", []))
        ocupados = total - len(faltantes)
        premio = PREMIO_ACTIVIDAD.get(ping['actividad'], "💰 ~400k silver | ⭐ ~1M fama / hora")
        regs = ping.get("registrations", {})
        if regs:
            ya_anotados = ", ".join([f"<@{uid}>" for uid in regs.keys()])
            social = f"✅ Ya están: {ya_anotados}\n"
        else:
            social = ""
        if len(faltantes) == 0:
            if ping.get("aviso_completo"): return
            ping["aviso_completo"] = True
            save_pings()
            plantilla = ping.get("mensaje_completo") or MENSAJE_COMPLETO_DEFECTO
            texto = _formatear_mensaje(plantilla, ping, ocupados, total, "", premio, link, ultimo_usuario, social)
            await channel.send(texto)
            return
        minutos = minutos_para_partir(ping)
        falta_uno = len(faltantes) == 1
        quedan_20 = minutos is not None and 0 <= minutos <= 20
        es_aviso_final = minutos is not None and 0 <= minutos <= 5
        if not (falta_uno or quedan_20):
            return
        if es_aviso_final:
            if ping.get("ya_aviso_5min"): return
            ping["ya_aviso_5min"] = True
            ping["ya_aviso_falta_poco"] = True
        else:
            if ping.get("ya_aviso_falta_poco"): return
            ping["ya_aviso_falta_poco"] = True
        save_pings()
        if len(tipos) == 1: falta_texto = f"solo {tipos[0]}"
        elif len(tipos) == 2: falta_texto = f"solo {tipos[0]} y {tipos[1]}"
        else: falta_texto = "solo " + ", ".join(tipos[:-1]) + f" y {tipos[-1]}"
        if es_aviso_final:
            plantilla = ping.get("mensaje_5min") or MENSAJE_5MIN_DEFECTO
            titulo = "🔥 **¡Últimos 5 min! Partimos igual, no se cancela**"
        elif quedan_20 and not falta_uno:
            plantilla = ping.get("mensaje_20min") or MENSAJE_20MIN_DEFECTO
            titulo = "⏰ **¡Quedan 20 min para partir!**"
        else:
            plantilla = ping.get("mensaje_falta") or MENSAJE_FALTA_DEFECTO
            titulo = "⏳ **¡Falta poco para partir!**"
        texto = _formatear_mensaje(plantilla, ping, ocupados, total, falta_texto, premio, link, ultimo_usuario, social, titulo)
        await channel.send(texto)
        return
    except Exception as e:
        print(f"Error avisar_estado_ping: {e}", flush=True)

@tasks.loop(minutes=1)
async def revisar_pings_20min():
    for mid, ping in list(pings_db.items()):
        try:
            if not ping.get("avisos_enabled", False): continue
            if ping.get("aviso_completo"): continue
            if ping.get("ya_aviso_5min") and ping.get("ya_aviso_falta_poco"): continue
            minutos = minutos_para_partir(ping)
            if minutos is None: continue
            if 0 <= minutos <= 20:
                class Dummy:
                    mention = ""
                    display_name = ""
                    id = 0
                await avisar_estado_ping(bot, ping, int(mid), Dummy())
        except Exception as e:
            print(f"Error revisar_pings_20min {mid}: {e}", flush=True)

class AlbionBot(commands.Bot):
    async def setup_hook(self):
        stored = load_pings()
        pings_db.update(stored)
        compos = load_compos()
        compos_db.update(compos)
        for mid, ping in stored.items():
            try: self.add_view(InscripcionView(ping["roles"], int(mid), int(ping["thread_id"])), message_id=int(mid))
            except Exception as e: print(f"Error restaurando view {mid}: {e}", flush=True)
        self.add_view(MainView())
        if not revisar_pings_20min.is_running():
            revisar_pings_20min.start()
        print(f"Bot listo. Restaurados: {len(stored)} pings, {len(compos)} compos", flush=True)
bot = AlbionBot(command_prefix="!", intents=intents)
class InscripcionView(discord.ui.View):
    def __init__(self, roles, message_id, thread_id):
        super().__init__(timeout=None)
        self.add_item(InscripcionSelect(roles, message_id, thread_id))
        self.add_item(CancelarButton(message_id, thread_id))
        self.add_item(AnotarOtroButton(message_id, thread_id))
class InscripcionSelect(discord.ui.Select):
    def __init__(self, roles, message_id, thread_id):
        self.message_id = message_id; self.thread_id = thread_id
        ping = pings_db.get(str(message_id), {})
        regs = ping.get("registrations", {}) if ping else {}
        weapons = ping.get("weapons", []) if ping else []
        options = []
        for idx, role_slot in enumerate(roles):
            weapon = weapons[idx] if idx < len(weapons) else "—"
            ocupado = role_slot in regs.values()
            label = f"{role_slot}: {weapon}" if weapon != "—" else role_slot
            if ocupado: label += " - OCUPADO"
            options.append(discord.SelectOption(label=label[:100], value=role_slot, description=f"Arma: {weapon}" if weapon != "—" else "Sin arma definida", emoji="✅" if ocupado else "▫️"))
        super().__init__(placeholder="🎯 Elige tu slot...", options=options, min_values=1, max_values=1, custom_id=f"select_{message_id}", row=0)
    async def callback(self, interaction):
        try:
            ping = pings_db.get(str(self.message_id))
            if not ping: return await interaction.response.send_message("Ping no disponible", ephemeral=True, delete_after=5)
            elegido = self.values[0]
            regs = ping.setdefault("registrations", {})
            uid = str(interaction.user.id)
            if uid in regs:
                rol_viejo = regs[uid]
                if elegido == rol_viejo: return await interaction.response.send_message(f"Ya estás como {rol_viejo}.", ephemeral=True, delete_after=5)
                await interaction.response.defer(ephemeral=True)
                regs[uid] = elegido
                save_pings()
                await avisar_estado_ping(bot, ping, self.message_id, interaction.user)
                try:
                    thread = bot.get_channel(self.thread_id) or await bot.fetch_channel(self.thread_id)
                    await thread.send(f"{interaction.user.mention} cambió de {rol_viejo} a {elegido} 🔄")
                except Exception as e: print(f"Error thread cambio rol: {e}", flush=True)
                try:
                    channel = bot.get_channel(ping["channel_id"]) or await bot.fetch_channel(ping["channel_id"])
                    msg = await channel.fetch_message(self.message_id)
                    new_view = InscripcionView(ping["roles"], self.message_id, self.thread_id)
                    await msg.edit(embed=build_main_embed(ping), view=new_view)
                    bot.add_view(new_view, message_id=self.message_id)
                except Exception as e: print(f"Error edit msg cambio rol: {e}", flush=True)
                await interaction.followup.send(f"Te cambiaste de {rol_viejo} a {elegido}.", ephemeral=True, delete_after=5)
                return
            if elegido in regs.values(): return await interaction.response.send_message(f"Ese slot {elegido} ya está ocupado, elige otro.", ephemeral=True, delete_after=5)
            await interaction.response.defer(ephemeral=True)
            regs[uid] = elegido
            save_pings()
            await avisar_estado_ping(bot, ping, self.message_id, interaction.user)
            try:
                thread = bot.get_channel(self.thread_id) or await bot.fetch_channel(self.thread_id)
                await thread.send(f"{interaction.user.mention} se apuntó como {elegido} ✅")
            except Exception as e: print(f"Error thread inscripcion: {e}", flush=True)
            try:
                channel = bot.get_channel(ping["channel_id"]) or await bot.fetch_channel(ping["channel_id"])
                msg = await channel.fetch_message(self.message_id)
                new_view = InscripcionView(ping["roles"], self.message_id, self.thread_id)
                await msg.edit(embed=build_main_embed(ping), view=new_view)
                bot.add_view(new_view, message_id=self.message_id)
            except Exception as e: print(f"Error edit msg inscripcion: {e}", flush=True)
            await interaction.followup.send(f"Te apuntaste como {elegido}.", ephemeral=True, delete_after=5)
        except Exception as e:
            print(f"Error Inscripcion Select: {e}", flush=True)
            if not interaction.response.is_done():
                try: await interaction.response.send_message("Error al inscribirte, intenta de nuevo.", ephemeral=True, delete_after=5)
                except: pass
class CancelarButton(discord.ui.Button):
    def __init__(self, message_id, thread_id):
        super().__init__(label="❌ Cancelar", style=discord.ButtonStyle.danger, custom_id=f"cancel_{message_id}", row=1)
        self.message_id = message_id; self.thread_id = thread_id
    async def callback(self, interaction):
        try:
            ping = pings_db.get(str(self.message_id))
            if not ping: return await interaction.response.send_message("Ping no disponible", ephemeral=True, delete_after=5)
            uid = str(interaction.user.id)
            if uid not in ping.get("registrations", {}): return await interaction.response.send_message("No estás anotado.", ephemeral=True, delete_after=5)
            await interaction.response.defer(ephemeral=True)
            rol_lib = ping["registrations"].pop(uid)
            ping["aviso_completo"] = False
            if not ping.get("ya_aviso_5min"):
                ping["ya_aviso_falta_poco"] = False
            save_pings()
            await avisar_estado_ping(bot, ping, self.message_id, interaction.user)
            try:
                thread = bot.get_channel(self.thread_id) or await bot.fetch_channel(self.thread_id)
                await thread.send(f"{interaction.user.mention} canceló su inscripción como {rol_lib} ❌")
            except Exception as e: print(f"Error thread cancelar: {e}", flush=True)
            try:
                channel = bot.get_channel(ping["channel_id"]) or await bot.fetch_channel(ping["channel_id"])
                msg = await channel.fetch_message(self.message_id)
                new_view = InscripcionView(ping["roles"], self.message_id, self.thread_id)
                await msg.edit(embed=build_main_embed(ping), view=new_view)
                bot.add_view(new_view, message_id=self.message_id)
            except Exception as e: print(f"Error edit msg cancelar: {e}", flush=True)
            await interaction.followup.send(f"Cancelaste {rol_lib}", ephemeral=True, delete_after=5)
        except Exception as e: print(f"Error Cancelar: {e}", flush=True)

# --- ANOTAR A OTRO - ROL PRIMERO ---
class AnotarOtroButton(discord.ui.Button):
    def __init__(self, message_id, thread_id):
        super().__init__(label="👥 Otro", style=discord.ButtonStyle.success, custom_id=f"anotar_otro_{message_id}", row=1)
        self.message_id = message_id; self.thread_id = thread_id
    async def callback(self, interaction):
        ping = pings_db.get(str(self.message_id))
        if not ping:
            return await interaction.response.send_message("Ping no disponible", ephemeral=True)
        ocupados = list(ping.get("registrations", {}).values())
        libres = [r for r in ping.get("roles", []) if r not in ocupados]
        if not libres:
            return await interaction.response.send_message("❌ No quedan slots libres.", ephemeral=True)
        view = AnotarOtroView(self.message_id, self.thread_id)
        await interaction.response.send_message(f"👥 **PASO 1/2 - Elige el slot libre**\nQuedan {len(libres)} libres", view=view, ephemeral=True)
class AnotarOtroView(discord.ui.View):
    def __init__(self, message_id, thread_id):
        super().__init__(timeout=120); self.message_id = message_id; self.thread_id = thread_id
        self.rol_elegido = None
        self.add_item(AnotarOtroRolSelect(message_id, thread_id, self))
class AnotarOtroRolSelect(discord.ui.Select):
    def __init__(self, message_id, thread_id, parent_view):
        self.message_id = message_id; self.thread_id = thread_id; self.parent_view = parent_view
        ping = pings_db.get(str(message_id), {})
        regs = ping.get("registrations", {}) if ping else {}
        weapons = ping.get("weapons", []) if ping else []
        options = []
        for idx, role_slot in enumerate(ping.get("roles", [])):
            weapon = weapons[idx] if idx < len(weapons) else "—"
            if role_slot in regs.values(): continue
            label = f"{role_slot}: {weapon}" if weapon != "—" else role_slot
            options.append(discord.SelectOption(label=label[:100], value=role_slot))
        super().__init__(placeholder="PASO 1/2 - Elige el slot...", options=options, min_values=1, max_values=1, custom_id=f"anotar_rol_{message_id}")
    async def callback(self, interaction):
        self.parent_view.rol_elegido = self.values[0]
        self.parent_view.clear_items()
        self.parent_view.add_item(AnotarOtroUserSelect(self.message_id, self.thread_id, self.parent_view))
        rol_corto = self.values[0].split(":")[0]
        await interaction.response.edit_message(content=f"👥 **PASO 2/2 - ¿A quién anotas como {rol_corto}?**", view=self.parent_view)
class AnotarOtroUserSelect(discord.ui.UserSelect):
    def __init__(self, message_id, thread_id, parent_view):
        super().__init__(placeholder="PASO 2/2 - Elige a tu amigo...", min_values=1, max_values=1, custom_id=f"anotar_user_{message_id}")
        self.message_id = message_id; self.thread_id = thread_id; self.parent_view = parent_view
    async def callback(self, interaction):
        ping = pings_db.get(str(self.message_id))
        if not ping: return await interaction.response.send_message("Ping no disponible", ephemeral=True)
        elegido = self.values[0]
        rol = self.parent_view.rol_elegido
        if str(elegido.id) in ping.get("registrations", {}):
            return await interaction.response.send_message(f"{elegido.display_name} ya está anotado.", ephemeral=True)
        if rol in ping.get("registrations", {}).values():
            return await interaction.response.send_message(f"Ese slot {rol} se acaba de ocupar.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        ping.setdefault("registrations", {})[str(elegido.id)] = rol
        save_pings()
        await avisar_estado_ping(bot, ping, self.message_id, interaction.user)
        target_member = interaction.guild.get_member(elegido.id) or await interaction.guild.fetch_member(elegido.id)
        try:
            thread = bot.get_channel(self.thread_id) or await bot.fetch_channel(self.thread_id)
            await thread.send(f"{target_member.mention} se apuntó como {rol} ✅ (anotado por {interaction.user.mention})")
        except Exception as e: print(f"Error thread anotar otro: {e}", flush=True)
        try:
            channel = bot.get_channel(ping["channel_id"]) or await bot.fetch_channel(ping["channel_id"])
            msg = await channel.fetch_message(self.message_id)
            new_view = InscripcionView(ping["roles"], self.message_id, self.thread_id)
            await msg.edit(embed=build_main_embed(ping), view=new_view)
            bot.add_view(new_view, message_id=self.message_id)
        except Exception as e: print(f"Error edit msg anotar otro: {e}", flush=True)
        await interaction.followup.send(f"✅ Anotaste a **{target_member.display_name}** como {rol}.", ephemeral=True)

class WeaponModal(discord.ui.Modal, title="Arma para este rol (opcional)"):
    arma = discord.ui.TextInput(label="¿Qué arma? (opcional)", placeholder="Déjalo vacío si no importa", max_length=30, required=False)
    def __init__(self, user_id, rol):
        super().__init__(timeout=None); self.user_id = user_id; self.rol = rol
    async def on_submit(self, interaction):
        try:
            data = ping_data.get(self.user_id)
            if not data: return await interaction.response.send_message("❌ Sesión expirada, usa !ping de nuevo", ephemeral=True, delete_after=5)
            texto_arma = str(self.arma).strip() or "—"
            data["roles"].append(self.rol); data["weapons"].append(texto_arma)
            await interaction.response.edit_message(embed=build_roles_embed(self.user_id), view=RolesView(self.user_id))
        except Exception as e: print(f"Error WeaponModal: {e}", flush=True)

# --- COMPOSICIONES: GUARDAR / CARGAR / BORRAR ---
class GuardarCompoModal(discord.ui.Modal, title="Guardar compo"):
    nombre = discord.ui.TextInput(label="Nombre de la compo", placeholder="Ej: Roaming 20 full", max_length=50)
    def __init__(self, user_id):
        super().__init__(timeout=None); self.user_id = user_id
    async def on_submit(self, interaction):
        try:
            data = ping_data.get(self.user_id)
            if not data or not data.get("roles"):
                return await interaction.response.send_message("❌ No hay roles para guardar.", ephemeral=True)
            nombre = str(self.nombre).strip()
            if not nombre:
                return await interaction.response.send_message("❌ Ponle un nombre.", ephemeral=True)
            if nombre in compos_db:
                return await interaction.response.send_message(f"❌ Ya existe una compo llamada '{nombre}'. Usa otro nombre.", ephemeral=True)
            compos_db[nombre] = {"actividad": data["actividad"], "roles": list(data["roles"]), "weapons": list(data["weapons"]), "cupos": data["cupos"], "creador": interaction.user.display_name}
            save_compos()
            await interaction.response.send_message(f"✅ Compo '{nombre}' guardada ({data['actividad']} - {len(data['roles'])} slots)", ephemeral=True)
        except Exception as e: print(f"Error GuardarCompo: {e}", flush=True)

class CargarCompoView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=120); self.user_id = user_id
        self.add_item(CargarCompoSelect(user_id))
    @discord.ui.button(label="🗑️ Borrar compo", style=discord.ButtonStyle.danger, custom_id="borrar_compo_btn", row=1)
    async def borrar(self, interaction, button):
        await interaction.response.edit_message(embed=discord.Embed(title="🗑️ Borrar compo", description="Elige cuál quieres borrar", color=0xD4A44A), view=BorrarCompoView(self.user_id))

class CargarCompoSelect(discord.ui.Select):
    def __init__(self, user_id):
        self.user_id = user_id
        data = ping_data.get(user_id, {})
        actividad_actual = data.get("actividad", "")
        # Solo muestra compos de la misma actividad, si no hay, muestra todas
        filtradas = {k:v for k,v in compos_db.items() if v.get("actividad") == actividad_actual} or compos_db
        options = []
        for nombre, compo in list(filtradas.items())[:25]:
            options.append(discord.SelectOption(label=f"{nombre} ({compo.get('actividad','')})"[:100], value=nombre, description=f"{len(compo.get('roles',[]))} slots"))
        super().__init__(placeholder="📂 Elige una compo guardada...", options=options, min_values=1, max_values=1, custom_id="cargar_compo_select")
    async def callback(self, interaction):
        nombre = self.values[0]
        compo = compos_db.get(nombre)
        if not compo:
            return await interaction.response.send_message("Esa compo ya no existe.", ephemeral=True)
        data = ping_data.get(self.user_id)
        if not data:
            return await interaction.response.send_message("Sesión expirada.", ephemeral=True)
        # Si la compo es de otra actividad, avisa pero igual la carga
        data["roles"] = list(compo["roles"])
        data["weapons"] = list(compo["weapons"])
        data["cupos"] = compo.get("cupos", len(compo["roles"]))
        await interaction.response.edit_message(embed=build_roles_embed(self.user_id), view=RolesView(self.user_id))

class BorrarCompoView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=120); self.user_id = user_id
        self.add_item(BorrarCompoSelect(user_id))
class BorrarCompoSelect(discord.ui.Select):
    def __init__(self, user_id):
        self.user_id = user_id
        options = [discord.SelectOption(label=nombre[:100], value=nombre) for nombre in list(compos_db.keys())[:25]]
        super().__init__(placeholder="🗑️ Elige compo a borrar...", options=options, min_values=1, max_values=1, custom_id="borrar_compo_select")
    async def callback(self, interaction):
        nombre = self.values[0]
        if nombre in compos_db:
            del compos_db[nombre]
            save_compos()
            await interaction.response.edit_message(embed=discord.Embed(title=f"✅ '{nombre}' borrada", description=f"Quedan {len(compos_db)} compos guardadas.", color=0xD4A44A), view=None)
        else:
            await interaction.response.send_message("Ya no existe.", ephemeral=True)

class RolesView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=None); self.user_id = user_id
    @discord.ui.button(label="🛡️ Tanque", style=discord.ButtonStyle.secondary, custom_id="r_tanque", row=0)
    async def tanque(self, i, b):
        try: await i.response.send_modal(WeaponModal(self.user_id, "Tanque"))
        except Exception as e: print(f"Error tanque: {e}", flush=True)
    @discord.ui.button(label="💚 Healer", style=discord.ButtonStyle.secondary, custom_id="r_healer", row=0)
    async def healer(self, i, b):
        try: await i.response.send_modal(WeaponModal(self.user_id, "Healer"))
        except Exception as e: print(f"Error healer: {e}", flush=True)
    @discord.ui.button(label="⚔️ Dps", style=discord.ButtonStyle.secondary, custom_id="r_dps", row=0)
    async def dps(self, i, b):
        try: await i.response.send_modal(WeaponModal(self.user_id, "Dps"))
        except Exception as e: print(f"Error dps: {e}", flush=True)
    @discord.ui.button(label="🔮 Soporte", style=discord.ButtonStyle.secondary, custom_id="r_soporte", row=0)
    async def soporte(self, i, b):
        try: await i.response.send_modal(WeaponModal(self.user_id, "Soporte"))
        except Exception as e: print(f"Error soporte: {e}", flush=True)
    @discord.ui.button(label="↩️ Quitar último", style=discord.ButtonStyle.danger, row=1, custom_id="r_quitar")
    async def quitar(self, interaction, button):
        try:
            data = ping_data.get(self.user_id)
            if not data or not data["roles"]: return await interaction.response.send_message("No hay roles para quitar.", ephemeral=True, delete_after=3)
            data["roles"].pop()
            if data["weapons"]: data["weapons"].pop()
            await interaction.response.edit_message(embed=build_roles_embed(self.user_id), view=RolesView(self.user_id))
        except Exception as e: print(f"Error quitar: {e}", flush=True)
    @discord.ui.button(label="Siguiente →", style=discord.ButtonStyle.success, row=1, custom_id="r_siguiente")
    async def siguiente(self, interaction, button):
        try:
            data = ping_data.get(self.user_id)
            if not data: return await interaction.response.send_message("Sesión expirada", ephemeral=True, delete_after=5)
            if len(data["roles"]) != data["cupos"]: return await interaction.response.send_message(f"Llena {data['cupos']} slots. Llevas {len(data['roles'])}/{data['cupos']}", ephemeral=True, delete_after=5)
            await interaction.response.edit_message(embed=discord.Embed(title="💬 Elige sala y escribe comentario", description="Elige donde se enviará el @everyone", color=0xD4A44A), view=CanalView(self.user_id, interaction.guild))
        except Exception as e: print(f"Error siguiente: {e}", flush=True)
    @discord.ui.button(label="💾 Guardar compo", style=discord.ButtonStyle.primary, custom_id="guardar_compo", row=2)
    async def guardar(self, interaction, button):
        try:
            data = ping_data.get(self.user_id)
            if not data or not data.get("roles"):
                return await interaction.response.send_message("❌ Primero arma al menos 1 rol para guardar.", ephemeral=True)
            await interaction.response.send_modal(GuardarCompoModal(self.user_id))
        except Exception as e: print(f"Error guardar compo: {e}", flush=True)
    @discord.ui.button(label="📂 Cargar compo", style=discord.ButtonStyle.primary, custom_id="cargar_compo", row=2)
    async def cargar(self, interaction, button):
        try:
            if not compos_db:
                return await interaction.response.send_message("❌ No hay compos guardadas todavía.\nArma una y aprieta 💾 Guardar compo.", ephemeral=True)
            await interaction.response.send_message(embed=discord.Embed(title="📂 Cargar compo", description="Elige una compo guardada para esta actividad", color=0xD4A44A), view=CargarCompoView(self.user_id), ephemeral=True)
        except Exception as e: print(f"Error cargar compo: {e}", flush=True)

class ComentarioModal(discord.ui.Modal, title="Comentario final"):
    coment = discord.ui.TextInput(label="Comentario", required=False, style=discord.TextStyle.long, placeholder="Ej: IP 1400+, salimos de Martlock")
    def __init__(self, user_id):
        super().__init__(timeout=None); self.user_id = user_id
    async def on_submit(self, interaction):
        try:
            await interaction.response.defer(ephemeral=True)
            data = ping_data.get(self.user_id)
            if not data: return await interaction.followup.send("Sesión expirada", ephemeral=True, delete_after=5)
            data["comentario"] = str(self.coment) or "Sin comentario"
            signup_roles = number_role_slots(data["roles"])
            guild = interaction.guild
            target = discord.utils.get(guild.text_channels, name=data["canal_id"]) or interaction.channel
            temp_ping = {"actividad": data["actividad"], "fecha": data["fecha"], "hora": data["hora"], "roles": signup_roles, "weapons": data["weapons"], "registrations": {}, "comentario": data["comentario"], "creador": interaction.user.display_name}
            embed = build_main_embed(temp_ping)
            message = await target.send(content="@everyone", embed=embed)
            thread = await message.create_thread(name=f"Inscripciones {data['actividad']} {data['fecha']}"[:100], auto_archive_duration=60)
            ping = {"guild_id": interaction.guild_id, "channel_id": target.id, "thread_id": thread.id, "roles": signup_roles, "weapons": data["weapons"], "registrations": {}, "actividad": data["actividad"], "fecha": data["fecha"], "hora": data["hora"], "comentario": data["comentario"], "creador": interaction.user.display_name, "creador_id": interaction.user.id,
                    "avisos_enabled": data.get("avisos_enabled", False),
                    "avisos_channel_id": data.get("avisos_channel_id"),
                    "mensaje_falta": data.get("mensaje_falta") or MENSAJE_FALTA_DEFECTO,
                    "mensaje_20min": data.get("mensaje_20min") or MENSAJE_20MIN_DEFECTO,
                    "mensaje_5min": data.get("mensaje_5min") or MENSAJE_5MIN_DEFECTO,
                    "mensaje_completo": data.get("mensaje_completo") or MENSAJE_COMPLETO_DEFECTO}
            pings_db[str(message.id)] = ping
            save_pings()
            view = InscripcionView(ping["roles"], message.id, thread.id)
            await message.edit(view=view)
            bot.add_view(view, message_id=message.id)
            await thread.send(f"Hilo de inscripción creado por {interaction.user.mention} - PING_CREADO | Creador: <@{interaction.user.id}>")
            try: await interaction.delete_original_response()
            except: pass
            await interaction.followup.send(f"✅ Ping enviado en {target.mention}", ephemeral=True, delete_after=10)
        except Exception as e:
            print(f"Error ComentarioModal: {e}", flush=True)
            try: await interaction.followup.send(f"Error creando ping: {e}", ephemeral=True, delete_after=10)
            except: pass

class CanalSelect(discord.ui.Select):
    def __init__(self, user_id, guild):
        self.user_id = user_id
        canales = [c for c in guild.text_channels if c.permissions_for(guild.me).send_messages][:25]
        options = [discord.SelectOption(label=f"#{c.name}", value=c.name) for c in canales]
        super().__init__(placeholder="1. Elige la sala del ping...", options=options, min_values=1, max_values=1, custom_id="canal_select")
    async def callback(self, interaction):
        try:
            ping_data[self.user_id]["canal_id"] = self.values[0]
            await interaction.response.edit_message(embed=discord.Embed(title=f"✅ Sala del ping: #{self.values[0]}", description="¿Quieres avisos de 'falta poco' / '20 min' / '5 min' / 'ping completo'?", color=0xD4A44A), view=AvisosView(self.user_id, interaction.guild))
        except Exception as e: print(f"Error canal: {e}", flush=True)
class AvisosView(discord.ui.View):
    def __init__(self, user_id, guild):
        super().__init__(timeout=None); self.user_id = user_id; self.guild = guild
    @discord.ui.button(label="❌ Sin avisos", style=discord.ButtonStyle.secondary, custom_id="avisos_no")
    async def sin_avisos(self, interaction, button):
        ping_data[self.user_id]["avisos_enabled"] = False
        ping_data[self.user_id]["avisos_channel_id"] = None
        ping_data[self.user_id]["mensaje_falta"] = MENSAJE_FALTA_DEFECTO
        ping_data[self.user_id]["mensaje_20min"] = MENSAJE_20MIN_DEFECTO
        ping_data[self.user_id]["mensaje_5min"] = MENSAJE_5MIN_DEFECTO
        ping_data[self.user_id]["mensaje_completo"] = MENSAJE_COMPLETO_DEFECTO
        await interaction.response.edit_message(embed=discord.Embed(title="✅ Sin avisos", description="No se mandará spam de falta poco / completo", color=0xD4A44A), view=ComentarioButtonView(self.user_id))
    @discord.ui.button(label="✅ Con avisos", style=discord.ButtonStyle.success, custom_id="avisos_si")
    async def con_avisos(self, interaction, button):
        ping_data[self.user_id]["avisos_enabled"] = True
        await interaction.response.edit_message(embed=discord.Embed(title="¿En qué sala mando los avisos?", description="Elige donde va el @everyone de falta poco / completo", color=0xD4A44A), view=AvisosCanalView(self.user_id, self.guild))
class AvisosCanalView(discord.ui.View):
    def __init__(self, user_id, guild):
        super().__init__(timeout=None); self.user_id = user_id; self.add_item(AvisosCanalSelect(user_id, guild))
class AvisosCanalSelect(discord.ui.Select):
    def __init__(self, user_id, guild):
        self.user_id = user_id
        canales = [c for c in guild.text_channels if c.permissions_for(guild.me).send_messages][:25]
        options = [discord.SelectOption(label=f"#{c.name}", value=str(c.id)) for c in canales]
        super().__init__(placeholder="Elige sala para los avisos...", options=options, min_values=1, max_values=1, custom_id="avisos_canal_select")
    async def callback(self, interaction):
        ping_data[self.user_id]["avisos_channel_id"] = int(self.values[0])
        ping_data[self.user_id]["mensaje_falta"] = MENSAJE_FALTA_DEFECTO
        ping_data[self.user_id]["mensaje_20min"] = MENSAJE_20MIN_DEFECTO
        ping_data[self.user_id]["mensaje_5min"] = MENSAJE_5MIN_DEFECTO
        ping_data[self.user_id]["mensaje_completo"] = MENSAJE_COMPLETO_DEFECTO
        canal = interaction.guild.get_channel(int(self.values[0]))
        ejemplo_falta = "⏳ **¡Falta poco para partir!**\n⚔️ **Roaming** - 20/12 21:30 UTC\n👥 Vamos 17/20 - **Falta solo Healer para partir con Roaming** 🙏\n🎁 **Premio: ~700k silver**\n📌 Anótense acá: [link al ping]"
        ejemplo_completo = "✅ **¡PING COMPLETO!**\n⚔️ **Roaming** - 20/12 21:30 UTC\n👥 Compo completa (20/20)"
        await interaction.response.edit_message(embed=discord.Embed(title=f"✅ Avisos en #{canal.name}", description=f"Así se va a ver:\n\n**FALTA POCO:**\n{ejemplo_falta}\n\n**COMPLETO:**\n{ejemplo_completo}\n\n¿Lo dejas así o editas alguno?", color=0xD4A44A), view=EditarMensajeView(self.user_id))
class EditarMensajeView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=None); self.user_id = user_id
        self.add_item(EditarMensajeSelect(user_id))
    @discord.ui.button(label="✅ Usar por defecto", style=discord.ButtonStyle.success, custom_id="usar_defecto", row=1)
    async def usar_defecto(self, interaction, button):
        await interaction.response.edit_message(embed=discord.Embed(title="✅ Listo", description="Mensajes por defecto guardados.\nAhora escribe el comentario final", color=0xD4A44A), view=ComentarioButtonView(self.user_id))
class EditarMensajeSelect(discord.ui.Select):
    def __init__(self, user_id):
        self.user_id = user_id
        options = [
            discord.SelectOption(label="Editar Falta Poco", value="falta", emoji="✏️"),
            discord.SelectOption(label="Editar 20 Min", value="20min", emoji="✏️"),
            discord.SelectOption(label="Editar 5 Min", value="5min", emoji="✏️"),
            discord.SelectOption(label="Editar Completo", value="completo", emoji="✏️"),
        ]
        super().__init__(placeholder="✏️ Editar un mensaje...", options=options, min_values=1, max_values=1, custom_id="editar_mensaje_select", row=0)
    async def callback(self, interaction):
        await interaction.response.send_modal(EditarMensajeModal(self.user_id, self.values[0]))
class EditarMensajeModal(discord.ui.Modal, title="Editar mensaje"):
    texto = discord.ui.TextInput(label="Mensaje", style=discord.TextStyle.long, placeholder="Escribe tu mensaje. Puedes usar {actividad} {fecha} {hora} {falta} {link}", max_length=1500, required=True)
    def __init__(self, user_id, tipo):
        super().__init__(timeout=None); self.user_id = user_id; self.tipo = tipo
        key = {"falta":"mensaje_falta","20min":"mensaje_20min","5min":"mensaje_5min","completo":"mensaje_completo"}.get(tipo, "mensaje_falta")
        self.texto.default = ping_data.get(user_id, {}).get(key) or ""
    async def on_submit(self, interaction):
        key = {"falta":"mensaje_falta","20min":"mensaje_20min","5min":"mensaje_5min","completo":"mensaje_completo"}.get(self.tipo, "mensaje_falta")
        ping_data[self.user_id][key] = str(self.texto)
        await interaction.response.send_message(f"✅ Mensaje de {self.tipo} guardado.", view=EditarMensajeView(self.user_id), ephemeral=True)

class ComentarioButtonView(discord.ui.View):
    def __init__(self, user_id): super().__init__(timeout=None); self.user_id = user_id
    @discord.ui.button(label="💬 Escribir Comentario y Enviar", style=discord.ButtonStyle.success, custom_id="escribir_coment")
    async def escribir(self, interaction, button):
        try: await interaction.response.send_modal(ComentarioModal(self.user_id))
        except Exception as e: print(f"Error escribir coment: {e}", flush=True)
class CanalView(discord.ui.View):
    def __init__(self, user_id, guild): super().__init__(timeout=None); self.user_id = user_id; self.add_item(CanalSelect(user_id, guild))
class FechaCorreccionView(discord.ui.View):
    def __init__(self, user_id, actividad, defaults):
        super().__init__(timeout=None); self.user_id = user_id; self.actividad = actividad; self.defaults = dict(defaults)
    @discord.ui.button(label="Corregir datos", style=discord.ButtonStyle.primary, custom_id="corregir_datos")
    async def corregir(self, interaction, button):
        if interaction.user.id != self.user_id: return await interaction.response.send_message("Solo quien inició este ping puede corregir.", ephemeral=True, delete_after=5)
        try: await interaction.response.send_modal(FechaModal(self.user_id, self.actividad, defaults=self.defaults))
        except Exception as e: print(f"Error corregir: {e}", flush=True)
class FechaModal(discord.ui.Modal, title="Fecha Hora Cupos"):
    fecha = discord.ui.TextInput(label="DD/MM", placeholder="20/10")
    hora = discord.ui.TextInput(label="HH:MM UTC", placeholder="21:30")
    cupos = discord.ui.TextInput(label="Cupos 1-20", placeholder="20")
    def __init__(self, user_id, actividad, defaults=None):
        super().__init__(timeout=None); self.user_id = user_id; self.actividad = actividad
        if defaults:
            self.fecha.default = defaults.get("fecha") or None; self.hora.default = defaults.get("hora") or None; self.cupos.default = defaults.get("cupos") or None
    async def on_submit(self, interaction):
        try:
            await interaction.response.defer(ephemeral=True)
            fecha = str(self.fecha).strip(); hora = str(self.hora).strip(); cupos_texto = str(self.cupos).strip()
            errores = []
            fecha_valida = bool(re.fullmatch(r"\d{2}/\d{2}", fecha))
            if fecha_valida:
                try: datetime.strptime(f"{fecha}/2000", "%d/%m/%Y")
                except: fecha_valida = False
            if not fecha_valida: errores.append("Fecha inválida. Usa DD/MM")
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", hora): errores.append("Hora inválida. Usa HH:MM")
            try: cupos = int(cupos_texto)
            except: cupos = 0
            if not 1 <= cupos <= 20: errores.append("Cupos 1-20")
            if errores: return await interaction.followup.send("\n".join(errores), view=FechaCorreccionView(self.user_id, self.actividad, {"fecha": fecha, "hora": hora, "cupos": cupos_texto}), ephemeral=True)
            ping_data[self.user_id] = {"actividad": self.actividad, "fecha": fecha, "hora": hora, "cupos": cupos, "roles": [], "weapons": []}
            await interaction.followup.send(embed=build_roles_embed(self.user_id), view=RolesView(self.user_id), ephemeral=True)
        except Exception as e: print(f"Error FechaModal: {e}", flush=True)
class ActividadesView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=None); self.user_id = user_id
        for idx, act in enumerate(actividades): self.add_item(ActButton(act, row=idx // 3))
        self.add_item(AgregarButton())
        self.add_item(EliminarButton())
class ActButton(discord.ui.Button):
    def __init__(self, actividad, row=0):
        super().__init__(label=actividad, style=discord.ButtonStyle.secondary, custom_id=f"act_{actividad}", row=row); self.actividad = actividad
    async def callback(self, interaction):
        try: await interaction.response.send_modal(FechaModal(interaction.user.id, self.actividad))
        except Exception as e: print(f"Error ActButton: {e}", flush=True)
class AgregarButton(discord.ui.Button):
    def __init__(self): super().__init__(label="➕ Agregar", style=discord.ButtonStyle.success, row=2, custom_id="act_agregar")
    async def callback(self, interaction):
        try:
            if len(actividades) >= MAX_ACTIVIDADES:
                return await interaction.response.send_message(f"❌ Ya tienes {len(actividades)}/{MAX_ACTIVIDADES} actividades.\nDebes eliminar alguna actividad para agregar otra.", ephemeral=True)
            await interaction.response.send_modal(AgregarModal())
        except Exception as e: print(f"Error AgregarButton: {e}", flush=True)
class AgregarModal(discord.ui.Modal, title="Agregar actividad"):
    nombre = discord.ui.TextInput(label="Nombre", placeholder="Ej: ZVZ 20")
    async def on_submit(self, interaction):
        try:
            if len(actividades) >= MAX_ACTIVIDADES:
                return await interaction.response.send_message(f"❌ Ya tienes {len(actividades)}/{MAX_ACTIVIDADES} actividades.\nDebes eliminar alguna actividad para agregar otra.", ephemeral=True)
            nombre = str(self.nombre).strip()
            if not nombre:
                return await interaction.response.send_message("❌ El nombre no puede estar vacío.", ephemeral=True)
            if nombre in actividades:
                return await interaction.response.send_message(f"❌ '{nombre}' ya existe.", ephemeral=True)
            actividades.append(nombre)
            await interaction.response.send_message(f"✅ '{nombre}' agregada! ({len(actividades)}/{MAX_ACTIVIDADES})", ephemeral=True, delete_after=5)
        except Exception as e: print(f"Error AgregarModal: {e}", flush=True)
class EliminarButton(discord.ui.Button):
    def __init__(self): super().__init__(label="🗑️ Quitar actividad", style=discord.ButtonStyle.danger, row=3, custom_id="act_eliminar")
    async def callback(self, interaction):
        try:
            if not actividades:
                return await interaction.response.send_message("No hay actividades para eliminar.", ephemeral=True)
            await interaction.response.send_message(view=EliminarActividadView(interaction.user.id), embed=discord.Embed(title="🗑️ ¿Cuál actividad quieres eliminar?", description="Solo elimina del menú, no borra pings ya creados.", color=0xD4A44A), ephemeral=True)
        except Exception as e: print(f"Error EliminarButton: {e}", flush=True)
class EliminarActividadView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=120); self.user_id = user_id
        self.add_item(EliminarActividadSelect(user_id))
class EliminarActividadSelect(discord.ui.Select):
    def __init__(self, user_id):
        self.user_id = user_id
        options = [discord.SelectOption(label=act[:100], value=act) for act in actividades[:25]]
        super().__init__(placeholder="Elige la actividad a eliminar...", options=options, min_values=1, max_values=1, custom_id="eliminar_actividad_select")
    async def callback(self, interaction):
        elegida = self.values[0]
        view = ConfirmarEliminarView(self.user_id, elegida)
        await interaction.response.edit_message(embed=discord.Embed(title=f"¿Seguro que quieres eliminar '{elegida}'?", description="Ya no va a aparecer en el menú de crear ping.", color=0xD4A44A), view=view)
class ConfirmarEliminarView(discord.ui.View):
    def __init__(self, user_id, actividad):
        super().__init__(timeout=120); self.user_id = user_id; self.actividad = actividad
    @discord.ui.button(label="✅ Sí, eliminar", style=discord.ButtonStyle.danger, custom_id="confirmar_eliminar")
    async def confirmar(self, interaction, button):
        try:
            if self.actividad in actividades:
                actividades.remove(self.actividad)
                await interaction.response.edit_message(embed=discord.Embed(title=f"✅ '{self.actividad}' eliminada", description=f"Quedan {len(actividades)}/{MAX_ACTIVIDADES} actividades. Ya puedes agregar otra.", color=0xD4A44A), view=None)
            else:
                await interaction.response.send_message("Esa actividad ya no existe.", ephemeral=True)
        except Exception as e: print(f"Error confirmar eliminar: {e}", flush=True)
    @discord.ui.button(label="❌ Cancelar", style=discord.ButtonStyle.secondary, custom_id="cancelar_eliminar")
    async def cancelar(self, interaction, button):
        await interaction.response.edit_message(embed=discord.Embed(title="Cancelado", description="No se eliminó nada.", color=0xD4A44A), view=None)
class MainView(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="🎯 Crear Nuevo Ping", style=discord.ButtonStyle.primary, custom_id="crear_nuevo_ping_main")
    async def crear(self, interaction, button):
        try: await interaction.response.send_message(view=ActividadesView(interaction.user.id), embed=discord.Embed(title="Elige actividad", color=0xD4A44A), ephemeral=True)
        except Exception as e:
            print(f"Error crear ping: {e}", flush=True)
            if not interaction.response.is_done():
                try: await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                except: pass
@bot.command()
async def ping(ctx):
    await ctx.send(embed=discord.Embed(title="Panel de Pings Albion", color=0xD4A44A), view=MainView())
@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user}", flush=True)
import asyncio, time, sys
if __name__ == "__main__":
    Thread(target=run_flask, daemon=True).start()
    token = os.environ.get("TOKEN") or os.environ.get("DISCORD_TOKEN")
    if not token:
        print("FALTA TOKEN", flush=True)
        while True: time.sleep(3600)
    else:
        try:
            print("Intentando conectar bot...", flush=True); bot.run(token)
        except Exception as e:
            print(f"Bot se cayó: {e} - reiniciando en 60 seg...", flush=True); time.sleep(60); os.execv(sys.executable, [sys.executable, "main.py"])
