import requests
import sys
import time
import re
import random
import signal
from html import escape

BASE_URL = "https://api.vndb.org/kana/vn"
CHARACTER_URL = "https://api.vndb.org/kana/character"
VNDB_URL = "https://vndb.org"

TELEGRAM_API_URL = "https://api.telegram.org/bot"
TELEGRAM_MAX_LENGTH = 4096
TELEGRAM_CAPTION_MAX_LENGTH = 1024

running = True
processed_callbacks = set()

def signal_handler(sig, frame):
    global running
    print("\n🛑 Cerrando el bot...")
    running = False
    sys.exit(0)

def get_max_vn_id():
    payload = {
        "sort": "id",
        "reverse": True,
        "results": 1
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=10)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                max_id = results[0].get("id", "")
                if max_id.startswith('v'):
                    return int(max_id[1:])
        return 64547
    except Exception as e:
        print(f"error getting max ID: {e}")
        return 64547

def format_minutes(vn_data):
    length_minutes = vn_data.get("length_minutes")
    length_rating = vn_data.get("length")
    
    length_map = {
        1: "Very short (< 2 hours)",
        2: "Short (2-10 hours)",
        3: "Medium (10-30 hours)",
        4: "Long (30-50 hours)",
        5: "Very long (> 50 hours)"
    }
    
    if length_minutes:
        hours = length_minutes // 60
        mins = length_minutes % 60
        
        if length_minutes < 120:
            category = length_map[1]
        elif length_minutes < 600:
            category = length_map[2]
        elif length_minutes < 1800:
            category = length_map[3]
        elif length_minutes < 3000:
            category = length_map[4]
        else:
            category = length_map[5]
        
        if mins > 0:
            return f"{hours}h {mins}m ({category})"
        return f"{hours}h ({category})"
    elif length_rating and length_rating in length_map:
        return length_map[length_rating]
    else:
        return "Unknown"

def convert_vndb_format(text, hide_spoilers=False, vn_id=None):
    if not text:
        return "No description available"
    
    text = text.replace("<br>", "\n").replace("<br />", "\n").replace("&quot;", '"').replace("&amp;", "&")
    
    def replace_url(match):
        url = match.group(1)
        text_content = match.group(2)
        if url.startswith("/c"):
            return f'<a href="{VNDB_URL}{url}">{text_content}</a>'
        elif url.startswith("/v"):
            return f'<a href="{VNDB_URL}{url}">{text_content}</a>'
        else:
            return f'<a href="{url}">{text_content}</a>'
    
    if hide_spoilers:
        text = re.sub(r'\[spoiler\].*?\[/spoiler\]', '', text, flags=re.DOTALL)
    else:
        text = re.sub(r'\[spoiler\](.*?)\[/spoiler\]', r'<tg-spoiler>\1</tg-spoiler>', text, flags=re.DOTALL)
    
    text = re.sub(r'\[url=(.+?)\](.+?)\[/url\]', replace_url, text)
    text = re.sub(r'\[i\](.+?)\[/i\]', r'<i>\1</i>', text)
    text = re.sub(r'\[b\](.+?)\[/b\]', r'<b>\1</b>', text)
    
    return text

def clean_description(description, hide_spoilers=False, vn_id=None):
    if not description:
        return "No description available"
    return convert_vndb_format(description, hide_spoilers, vn_id)

def set_reaction(bot_token, chat_id, message_id, reaction, business_connection_id=None):
    url = f"{TELEGRAM_API_URL}{bot_token}/setMessageReaction"
    payload = {"chat_id": chat_id, "message_id": message_id, "reaction": [{"type": "emoji", "emoji": reaction}]}
    if business_connection_id:
        payload["business_connection_id"] = business_connection_id
    try:
        requests.post(url, json=payload, timeout=5)
    except:
        pass

def search_vn(name, limit=5):
    payload = {
        "filters": ["search", "=", name],
        "fields": "id,title,length_minutes,length,image.url,description,developers.name,relations.title,relations.relation,relations.relation_official,editions.lang,editions.official,released",
        "results": limit,
        "sort": "searchrank",
        "reverse": False
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            return results
        return None
    except Exception as e:
        print(f"error: {e}")
        return None

def search_by_id(vn_id):
    if not vn_id.startswith('v'):
        vn_id = f'v{vn_id}'
    
    payload = {
        "filters": ["id", "=", vn_id],
        "fields": "id,title,length_minutes,length,image.url,description,developers.name,screenshots.url,relations.title,relations.relation,relations.relation_official,editions.lang,editions.official,released"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                return results[0]
        return None
    except Exception as e:
        print(f"error: {e}")
        return None

def get_language_flag(lang):
    if not lang:
        return "🏳️"
    flags = {
        "en": "🇬🇧",
        "es": "🇪🇸",
        "ru": "🇷🇺",
        "zh": "🇨🇳",
        "zh-Hans": "🇨🇳",
        "zh-Hant": "🇹🇼",
        "ja": "🇯🇵",
        "ko": "🇰🇷",
        "fr": "🇫🇷",
        "de": "🇩🇪",
        "it": "🇮🇹",
        "pt": "🇵🇹",
        "pt-BR": "🇧🇷",
        "pl": "🇵🇱",
        "uk": "🇺🇦",
        "ar": "🇸🇦",
        "tr": "🇹🇷",
        "vi": "🇻🇳",
        "th": "🇹🇭",
        "id": "🇮🇩",
        "ms": "🇲🇾",
        "fil": "🇵🇭"
    }
    return flags.get(lang, "🏳️")

def get_relation_emoji(relation):
    relation_map = {
        "preq": "⬅️",
        "seq": "➡️",
        "fan": "🎮",
        "ser": "📚",
        "same": "🔄"
    }
    return relation_map.get(relation, "🔗")

def get_relation_name(relation):
    relation_names = {
        "preq": "Prequel",
        "seq": "Sequel",
        "fan": "Fan Disc",
        "ser": "Same Series",
        "same": "Same Setting"
    }
    return relation_names.get(relation, relation.upper())

def get_vn_screenshots(vn_id):
    if not vn_id.startswith('v'):
        vn_id = f'v{vn_id}'
    
    payload = {
        "filters": ["id", "=", vn_id],
        "fields": "screenshots.url"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                screenshots = results[0].get("screenshots", [])
                return [s.get("url") for s in screenshots if s.get("url")]
        return []
    except Exception as e:
        print(f"error getting screenshots: {e}")
        return []

def search_characters_general(search_term, search_type="name", limit=5):
    payload = {
        "fields": "id,name,original,image.url,vns.title,vns.role,description,sex,blood_type,height,weight,hips,bust,waist,cup,age,birthday,vns.spoiler",
        "results": limit
    }
    
    if search_type == "name":
        payload["filters"] = ["search", "=", search_term]
        payload["sort"] = "searchrank"
        payload["reverse"] = False
    elif search_type == "vn":
        if not search_term.startswith('v'):
            search_term = f'v{search_term}'
        payload["filters"] = ["vn", "=", ["id", "=", search_term]]
        payload["results"] = 100
    elif search_type == "id":
        if not search_term.startswith('c'):
            search_term = f'c{search_term}'
        payload["filters"] = ["id", "=", search_term]
        payload["results"] = 1
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(CHARACTER_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            
            for char in results:
                char_vns = []
                max_spoiler = 0
                target_role = "appears"
                
                vns_list = char.get("vns", [])
                if not isinstance(vns_list, list):
                    vns_list = []
                
                for vn_entry in vns_list:
                    role = vn_entry.get("role", "")
                    title = vn_entry.get("title", "")
                    vn_id_entry = vn_entry.get("id", "")
                    spoiler = vn_entry.get("spoiler", 0)
                    
                    if spoiler > max_spoiler:
                        max_spoiler = spoiler
                    
                    if role:
                        char_vns.append({
                            "role": role.lower(),
                            "title": title,
                            "id": vn_id_entry,
                            "spoiler": spoiler
                        })
                        if search_type == "vn" and vn_id_entry == search_term:
                            target_role = role.lower()
                
                char["_vns"] = char_vns
                char_roles = {v["role"] for v in char_vns}
                char["_roles"] = char_roles
                char["_max_spoiler"] = max_spoiler
                char["_role_in_target"] = target_role
            
            if search_type == "vn":
                filtered_results = []
                for c in results:
                    if c["_role_in_target"] in ["main", "primary"]:
                        filtered_results.append(c)
                results = filtered_results
            
            role_priority_target = {"main": 0, "primary": 1, "side": 2, "appears": 3}
            results.sort(key=lambda c: role_priority_target.get(c.get("_role_in_target", "appears"), 4))
            
            return results
        return None
    except Exception as e:
        print(f"error searching characters: {e}")
        return None

def search_character_by_id(char_id):
    if not char_id.startswith('c'):
        char_id = f'c{char_id}'
    
    payload = {
        "filters": ["id", "=", char_id],
        "fields": "id,name,original,image.url,vns.title,vns.role,description,sex,vns.spoiler"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(CHARACTER_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                char = results[0]
                char_vns = []
                max_spoiler = 0
                for vn_entry in char.get("vns", []):
                    role = vn_entry.get("role", "")
                    title = vn_entry.get("title", "")
                    vn_id_entry = vn_entry.get("id", "")
                    spoiler = vn_entry.get("spoiler", 0)
                    if spoiler > max_spoiler:
                        max_spoiler = spoiler
                    if role:
                        char_vns.append({
                            "role": role.lower(),
                            "title": title,
                            "id": vn_id_entry,
                            "spoiler": spoiler
                        })
                
                char["_vns"] = char_vns
                char_roles = {v["role"] for v in char_vns}
                char["_roles"] = char_roles
                char["_max_spoiler"] = max_spoiler
                return char
        return None
    except Exception as e:
        print(f"error searching character by id: {e}")
        return None

def get_va_for_character(char_id, vn_id):
    if not vn_id:
        if char_id.startswith('c'):
            char_data = search_character_by_id(char_id)
            if char_data and char_data.get("_vns"):
                vn_id = char_data["_vns"][0].get("id")
        if not vn_id:
            return None
    
    if not vn_id.startswith('v'):
        vn_id = f'v{vn_id}'
    
    payload = {
        "filters": ["id", "=", vn_id],
        "fields": "title,va.character.name,va.staff.name"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results and results[0].get("va"):
                for va in results[0]["va"]:
                    if va.get("character", {}).get("id") == char_id:
                        staff_name = va.get("staff", {}).get("name")
                        if staff_name:
                            return staff_name
        return None
    except Exception as e:
        print(f"error getting VA: {e}")
        return None

def get_character_details(char_id):
    if not char_id.startswith('c'):
        char_id = f'c{char_id}'
    
    payload = {
        "filters": ["id", "=", char_id],
        "fields": "blood_type,height,weight,hips,bust,waist,cup,age,birthday"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(CHARACTER_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                return results[0]
        return None
    except Exception as e:
        print(f"error getting character details: {e}")
        return None

def get_vn_tags(vn_id):
    if not vn_id.startswith('v'):
        vn_id = f'v{vn_id}'
    
    payload = {
        "filters": ["id", "=", vn_id],
        "fields": "tags.name,tags.spoiler,tags.rating,tags.lie"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                return results[0].get("tags", [])
        return []
    except Exception as e:
        print(f"error getting VN tags: {e}")
        return []

def format_vn_tags(tags, include_spoiler=False):
    if not tags:
        return None
    
    filtered_tags = []
    for tag in tags:
        spoiler = tag.get("spoiler", 0)
        lie = tag.get("lie", False)
        
        if spoiler > 0 and not include_spoiler:
            continue
        
        rating = tag.get("rating", 0.0)
        name = tag.get("name", "")
        
        if lie and include_spoiler:
            display_name = f"<del>{escape(name)}</del>"
        elif spoiler > 0 and include_spoiler:
            display_name = f"<tg-spoiler>{escape(name)}</tg-spoiler>"
        else:
            display_name = escape(name)
        
        filtered_tags.append((rating, display_name))
    
    filtered_tags.sort(key=lambda x: (-x[0], x[1].lower()))
    
    lines = []
    for rating, display_name in filtered_tags:
        rounded_rating = round(rating, 1)
        lines.append(f"{display_name} ({rounded_rating})")
    
    return "\n".join(lines) if lines else None

def get_chat_info(bot_token, chat_input):
    url = f"{TELEGRAM_API_URL}{bot_token}/getChat"
    payload = {"chat_id": chat_input}
    try:
        response = requests.get(url, params=payload, timeout=10)
        data = response.json()
        if data.get("ok"):
            result = data.get("result", {})
            chat_type = result.get("type")
            if chat_type == "private":
                return "Usuario"
            elif chat_type == "group":
                return "Grupo"
            elif chat_type == "supergroup":
                return "Supergrupo"
            elif chat_type == "channel":
                return "Canal"
            else:
                return chat_type.capitalize()
        return "No se pudo obtener información"
    except:
        return "No se pudo obtener información"

def check_admin_permission(bot_token, chat_id, user_id, permission):
    url = f"{TELEGRAM_API_URL}{bot_token}/getChatMember"
    payload = {"chat_id": chat_id, "user_id": user_id}
    try:
        response = requests.get(url, params=payload, timeout=10)
        data = response.json()
        if data.get("ok"):
            result = data.get("result", {})
            status = result.get("status")
            if status == "creator" or status == "administrator":
                if permission == "can_post_messages":
                    if status == "creator":
                        return True
                    can_post = result.get("can_post_messages", False)
                    return can_post
                return True
        return False
    except:
        return False

def get_chat_id_by_username(bot_token, username):
    url = f"{TELEGRAM_API_URL}{bot_token}/getChat"
    payload = {"chat_id": username}
    try:
        response = requests.get(url, params=payload, timeout=10)
        data = response.json()
        if data.get("ok"):
            return data.get("result", {}).get("id")
        return None
    except:
        return None

def get_character_traits(char_id):
    if not char_id.startswith('c'):
        char_id = f'c{char_id}'
    
    payload = {
        "filters": ["id", "=", char_id],
        "fields": "traits.name,traits.group_name,traits.spoiler,traits.lie,traits.sexual"
    }
    
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(CHARACTER_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                return results[0].get("traits", [])
        return []
    except Exception as e:
        print(f"error getting character traits: {e}")
        return []

def format_traits(traits, include_spoiler=False, include_h=False):
    if not traits:
        return None, False
    
    normal_groups = {}
    sexual_groups = {}
    has_sexual = False
    
    for trait in traits:
        group = trait.get("group_name", "Other")
        sexual = trait.get("sexual", False)
        spoiler = trait.get("spoiler", 0)
        lie = trait.get("lie", False)
        
        has_spoiler = spoiler > 0
        
        if has_spoiler and not include_spoiler:
            continue
        
        name = trait.get("name", "")
        
        if lie and include_spoiler:
            display_name = f"<del>{escape(name)}</del>"
        elif has_spoiler and include_spoiler:
            display_name = f"<tg-spoiler>{escape(name)}</tg-spoiler>"
        else:
            display_name = escape(name)
        
        if sexual:
            has_sexual = True
            if include_h:
                if group not in sexual_groups:
                    sexual_groups[group] = []
                sexual_groups[group].append(display_name)
        else:
            if group not in normal_groups:
                normal_groups[group] = []
            normal_groups[group].append(display_name)
    
    lines = []
    
    for group_name in sorted(normal_groups.keys()):
        if normal_groups[group_name]:
            lines.append(f"<b>{escape(group_name)}:</b> {', '.join(normal_groups[group_name])}")
            lines.append("")
    
    if lines and lines[-1] == "":
        lines.pop()
    
    if include_h and sexual_groups:
        if lines:
            lines.append("")
        for group_name in sorted(sexual_groups.keys()):
            if sexual_groups[group_name]:
                lines.append(f"<b>{escape(group_name)}:</b> {', '.join(sexual_groups[group_name])}")
                lines.append("")
        if lines and lines[-1] == "":
            lines.pop()
    
    result = "\n".join(lines) if lines else None
    return result, has_sexual

def check_trait_warnings(traits, include_spoiler):
    has_spoiler = any(t.get("spoiler", 0) > 0 for t in traits)
    has_lie = any(t.get("lie", False) for t in traits)
    
    if not include_spoiler and (has_spoiler or has_lie):
        if has_spoiler and has_lie:
            return "⚠️ There are lie and spoiler tags, use -spoiler in private to show"
        elif has_spoiler:
            return "⚠️ There are spoiler tags, use -spoiler in private to show"
        elif has_lie:
            return "⚠️ There are lie tags, use -spoiler in private to show"
    return None

def format_character_details(details):
    if not details:
        return None
    
    lines = []
    
    age = details.get("age")
    if age is not None:
        lines.append(f"Age: {age}")
    
    height = details.get("height")
    if height is not None:
        lines.append(f"Height: {height}cm")
    
    weight = details.get("weight")
    if weight is not None:
        lines.append(f"Weight: {weight}kg")
    
    blood_type = details.get("blood_type")
    if blood_type:
        lines.append(f"Blood: {blood_type}")
    
    bust = details.get("bust")
    waist = details.get("waist")
    hips = details.get("hips")
    if bust is not None or waist is not None or hips is not None:
        bust_str = str(bust) if bust is not None else "?"
        waist_str = str(waist) if waist is not None else "?"
        hips_str = str(hips) if hips is not None else "?"
        lines.append(f"Bust-Waist-Hips: {bust_str}-{waist_str}-{hips_str}cm")
    
    birthday = details.get("birthday")
    if birthday and len(birthday) == 2:
        months = ["January", "February", "March", "April", "May", "June", 
                  "July", "August", "September", "October", "November", "December"]
        month_name = months[birthday[0] - 1] if 1 <= birthday[0] <= 12 else str(birthday[0])
        lines.append(f"Birthday: {month_name} {birthday[1]}")
    
    return "\n".join(lines) if lines else None

def get_role_emoji(role):
    role_lower = role.lower()
    if role_lower == "main":
        return "⭐"
    elif role_lower == "primary":
        return "💜"
    elif role_lower == "side":
        return "📌"
    elif role_lower == "appears":
        return "👀"
    return "ℹ️"

def translate_role(role):
    role_lower = role.lower()
    if role_lower == "main":
        return "Protagonist"
    elif role_lower == "primary":
        return "Main"
    elif role_lower == "side":
        return "Side"
    elif role_lower == "appears":
        return "Appears"
    return role.title()

def character_has_spoiler(char):
    desc = char.get("description")
    if desc is None:
        return False
    return bool(re.search(r'\[spoiler\]', desc))

def send_message(bot_token, chat_id, text, reply_to_message_id=None, business_connection_id=None, protect_content=False, reply_markup=None):
    url = f"{TELEGRAM_API_URL}{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id
    if business_connection_id:
        payload["business_connection_id"] = business_connection_id
    if protect_content:
        payload["protect_content"] = True
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        response = requests.post(url, json=payload, timeout=10)
        return response.json().get("result", {}).get("message_id")
    except:
        return None

def edit_message(bot_token, chat_id, message_id, text, reply_markup=None):
    url = f"{TELEGRAM_API_URL}{bot_token}/editMessageText"
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        response = requests.post(url, json=payload, timeout=10)
        return response.json().get("ok", False)
    except:
        return False

def send_photo(bot_token, chat_id, photo_url, caption, reply_to_message_id=None, business_connection_id=None, protect_content=False, reply_markup=None):
    if photo_url and photo_url.startswith("http://"):
        photo_url = photo_url.replace("http://", "https://")
    
    url = f"{TELEGRAM_API_URL}{bot_token}/sendPhoto"
    payload = {"chat_id": chat_id, "photo": photo_url, "caption": caption, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id
    if business_connection_id:
        payload["business_connection_id"] = business_connection_id
    if protect_content:
        payload["protect_content"] = True
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        response = requests.post(url, json=payload, timeout=15)
        if response.status_code != 200:
            send_message(bot_token, chat_id, caption, reply_to_message_id, business_connection_id, protect_content)
        return response.json().get("result", {}).get("message_id")
    except:
        send_message(bot_token, chat_id, caption, reply_to_message_id, business_connection_id, protect_content)
        return None

def send_media_group(bot_token, chat_id, media_list, reply_to_message_id=None, business_connection_id=None, protect_content=False):
    if not media_list:
        return
    
    url = f"{TELEGRAM_API_URL}{bot_token}/sendMediaGroup"
    payload = {
        "chat_id": chat_id,
        "media": media_list,
        "disable_web_page_preview": True
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id
    if business_connection_id:
        payload["business_connection_id"] = business_connection_id
    if protect_content:
        payload["protect_content"] = True
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        return response.json().get("ok", False)
    except Exception as e:
        print(f"error sending media group: {e}")
        return False

def send_screenshots(bot_token, chat_id, vn_id, reply_to_message_id=None, business_connection_id=None, message_id_to_edit=None):
    screenshots = get_vn_screenshots(vn_id)
    
    if not screenshots:
        if message_id_to_edit:
            edit_message(bot_token, chat_id, message_id_to_edit, "No screenshots available for this VN")
        return
    
    if message_id_to_edit:
        edit_message(bot_token, chat_id, message_id_to_edit, f"📸 Sending {len(screenshots)} screenshots...")
    
    media_list = []
    for i, url in enumerate(screenshots):
        media_list.append({
            "type": "photo",
            "media": url
        })
    
    for i in range(0, len(media_list), 10):
        chunk = media_list[i:i+10]
        send_media_group(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id)
        if i + 10 < len(media_list):
            time.sleep(5)

def get_bot_user_id(bot_token):
    url = f"{TELEGRAM_API_URL}{bot_token}/getMe"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        return data.get("result", {}).get("id")
    except:
        return None

def is_private_chat(chat_id):
    return str(chat_id).startswith('-') == False

def set_my_commands(bot_token):
    url = f"{TELEGRAM_API_URL}{bot_token}/setMyCommands"
    commands = [
        {"command": "s", "description": "Search visual novel by name"},
        {"command": "id", "description": "Get visual novel by VNDB ID"},
        {"command": "c", "description": "Search characters by name or show from VN"},
        {"command": "r", "description": "Get random visual novel"},
        {"command": "help", "description": "Show help message"}
    ]
    payload = {"commands": commands}
    try:
        requests.post(url, json=payload, timeout=10)
    except:
        pass

def get_gender_emoji(sex):
    if not sex:
        return "❓"
    if isinstance(sex, list):
        sex = sex[0] if sex else None
    if sex == "m":
        return "♂️"
    elif sex == "f":
        return "♀️"
    return "❓"

def send_character_info(bot_token, chat_id, vn_id, include_all, include_spoiler, include_t, reply_to_message_id=None, business_connection_id=None):
    is_private = is_private_chat(chat_id)
    
    if not is_private and include_spoiler:
        send_message(bot_token, chat_id, "⚠️ Spoilers cannot be shown in groups. Use this command in private chat.", reply_to_message_id, business_connection_id)
        return
    
    raw_vn_id = vn_id
    searching_msg_id = send_message(bot_token, chat_id, f"Searching characters for VN ID: {vn_id}...", reply_to_message_id, business_connection_id)
    
    characters = search_characters_general(vn_id, "vn")
    
    if searching_msg_id:
        url = f"{TELEGRAM_API_URL}{bot_token}/deleteMessage"
        payload = {"chat_id": chat_id, "message_id": searching_msg_id}
        if business_connection_id:
            payload["business_connection_id"] = business_connection_id
        try:
            requests.post(url, json=payload, timeout=10)
        except:
            pass
    
    if not characters:
        msg = f"No characters found for VN ID: {vn_id}"
        if not include_spoiler and is_private:
            msg += " (spoiler filtered out, use -spoiler to include)"
        send_message(bot_token, chat_id, msg, reply_to_message_id, business_connection_id)
        return
    
    if not include_all:
        characters = [c for c in characters if c.get("_role_in_target") in ["main", "primary"]]
    
    if not characters:
        send_message(bot_token, chat_id, f"No main/primary characters found for VN ID: {vn_id}. Use -all to see all characters.", reply_to_message_id, business_connection_id)
        return
    
    vn = search_by_id(vn_id)
    vn_title = vn.get("title", vn_id) if vn else vn_id
    
    info_msg = f"<b>Characters for: {escape(vn_title)}</b>\n"
    if include_all and include_spoiler and is_private:
        info_msg += "<i>All characters including spoilers</i>"
    elif include_all and not include_spoiler:
        info_msg += "<i>All characters (spoilers hidden)</i>\n<i>Use -spoiler in private chat to reveal spoilers</i>"
    elif not include_all and include_spoiler and is_private:
        info_msg += "<i>Main characters including spoilers</i>"
    else:
        info_msg += "<i>Main characters only (spoilers hidden)</i>\n<i>Use -all to show all characters, -spoiler in private chat to reveal spoilers</i>"
    
    send_message(bot_token, chat_id, info_msg, reply_to_message_id, business_connection_id)
    time.sleep(0.3)
    
    for char in characters:
        name = char.get("name", "Unknown")
        original_name = char.get("original")
        char_id = char.get("id", "?")
        sex = char.get("sex", None)
        image = char.get("image", {}).get("url") if char.get("image") else None
        description = clean_description(char.get("description", ""), hide_spoilers=not (include_spoiler and is_private), vn_id=raw_vn_id)
        
        role_in_this_vn = char.get("_role_in_target", "appears")
        
        gender_emoji = get_gender_emoji(sex)
        
        all_roles = list(char.get("_roles", set()))
        role_display = []
        for role in sorted(all_roles):
            emoji = get_role_emoji(role)
            translated = translate_role(role)
            role_display.append(f"{emoji} {translated}")
        role_text = ", ".join(role_display)
        
        char_text_parts = []
        char_text_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
        if original_name:
            char_text_parts.append(f"Original name: {escape(original_name)}\n")
        char_text_parts.append(f"ID: <a href='{VNDB_URL}/{char_id}'><code>{char_id}</code></a>\n")
        char_text_parts.append(f"Role: {role_text}\n")
        
        vns_info = char.get("_vns", [])
        if vns_info and include_all:
            role_priority_sort = {"main": 0, "primary": 1, "side": 2, "appears": 3}
            vns_info_sorted = sorted(vns_info, key=lambda v: role_priority_sort.get(v.get("role", "appears"), 4))
            unique_titles = {}
            for v in vns_info_sorted:
                title = v.get("title", "Unknown VN")
                vid = v.get("id", "")
                role = v.get("role", "appears")
                if title not in unique_titles:
                    unique_titles[title] = {"id": vid, "role": role}
            
            if unique_titles:
                vn_list = []
                for title, info in unique_titles.items():
                    vid = info["id"]
                    role = info["role"]
                    role_emoji = get_role_emoji(role)
                    vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
                char_text_parts.append("VN:\n" + "\n".join(vn_list) + "\n")
        elif role_in_this_vn != "appears":
            role_emoji = get_role_emoji(role_in_this_vn)
            char_text_parts.append(f'{role_emoji} <a href="{VNDB_URL}/{vn_id}">{escape(vn_title)}</a>\n')
        
        char_text_parts.append(f"\n<b>Description:</b>\n{description}")
        
        char_text = "".join(char_text_parts)
        
        if image:
            if len(char_text) <= TELEGRAM_CAPTION_MAX_LENGTH:
                send_photo(bot_token, chat_id, image, char_text, reply_to_message_id, business_connection_id, False)
            else:
                caption_parts = []
                caption_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
                if original_name:
                    caption_parts.append(f"Original name: {escape(original_name)}\n")
                caption_parts.append(f"ID: <a href='{VNDB_URL}/{char_id}'><code>{char_id}</code></a>\n")
                caption_parts.append(f"Role: {role_text}\n")
                
                if vns_info and include_all:
                    role_priority_sort = {"main": 0, "primary": 1, "side": 2, "appears": 3}
                    vns_info_sorted = sorted(vns_info, key=lambda v: role_priority_sort.get(v.get("role", "appears"), 4))
                    unique_titles = {}
                    for v in vns_info_sorted:
                        title = v.get("title", "Unknown VN")
                        vid = v.get("id", "")
                        role = v.get("role", "appears")
                        if title not in unique_titles:
                            unique_titles[title] = {"id": vid, "role": role}
                    
                    if unique_titles:
                        vn_list = []
                        for title, info in unique_titles.items():
                            vid = info["id"]
                            role = info["role"]
                            role_emoji = get_role_emoji(role)
                            vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
                        caption_parts.append("VN:\n" + "\n".join(vn_list))
                elif role_in_this_vn != "appears":
                    role_emoji = get_role_emoji(role_in_this_vn)
                    caption_parts.append(f'{role_emoji} <a href="{VNDB_URL}/{vn_id}">{escape(vn_title)}</a>')
                
                caption_text = "".join(caption_parts)
                send_photo(bot_token, chat_id, image, caption_text, reply_to_message_id, business_connection_id, False)
                
                desc_text = f"<b>Description:</b>\n{description}"
                if len(desc_text) <= TELEGRAM_MAX_LENGTH:
                    send_message(bot_token, chat_id, desc_text, reply_to_message_id, business_connection_id, False)
                else:
                    while desc_text:
                        chunk = desc_text[:TELEGRAM_MAX_LENGTH]
                        send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id, False)
                        desc_text = desc_text[TELEGRAM_MAX_LENGTH:]
        else:
            if len(char_text) <= TELEGRAM_MAX_LENGTH:
                send_message(bot_token, chat_id, char_text, reply_to_message_id, business_connection_id, False)
            else:
                while char_text:
                    chunk = char_text[:TELEGRAM_MAX_LENGTH]
                    send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id, False)
                    char_text = char_text[TELEGRAM_MAX_LENGTH:]
        
        if include_t:
            traits = get_character_traits(char_id)
            spoiler_warning = check_trait_warnings(traits, include_spoiler and is_private)
            traits_text, has_sexual = format_traits(traits, include_spoiler and is_private, False)
            if traits_text:
                time.sleep(0.3)
                warning_msg = ""
                if has_sexual and not False:
                    warning_msg = "🔞 There are sexual tags hidden, use -h to show"
                elif spoiler_warning:
                    warning_msg = spoiler_warning
                
                final_text = f"<b>🏷️ Tags for {escape(name)}:</b>"
                if warning_msg:
                    final_text += f"\n{warning_msg}"
                final_text += f"\n\n{traits_text}"
                send_message(bot_token, chat_id, final_text, reply_to_message_id, business_connection_id, False)
        
        time.sleep(0.3)

def send_single_character(bot_token, chat_id, char_id, include_spoiler, include_h, include_t, reply_to_message_id=None, business_connection_id=None):
    is_private = is_private_chat(chat_id)
    
    if not is_private and include_spoiler:
        send_message(bot_token, chat_id, f"⚠️ Spoilers cannot be shown in groups. Use <code>/c {char_id}</code> without -spoiler.", reply_to_message_id, business_connection_id)
        return
    
    searching_msg_id = send_message(bot_token, chat_id, f"Searching character: {char_id}...", reply_to_message_id, business_connection_id)
    
    character = search_character_by_id(char_id)
    
    if searching_msg_id:
        url = f"{TELEGRAM_API_URL}{bot_token}/deleteMessage"
        payload = {"chat_id": chat_id, "message_id": searching_msg_id}
        if business_connection_id:
            payload["business_connection_id"] = business_connection_id
        try:
            requests.post(url, json=payload, timeout=10)
        except:
            pass
    
    if not character:
        send_message(bot_token, chat_id, f"Character '{char_id}' not found", reply_to_message_id, business_connection_id)
        return
    
    has_spoiler_level = character.get("_max_spoiler", 0) > 0
    has_text_spoiler = character_has_spoiler(character)
    
    if not is_private and has_spoiler_level:
        send_message(bot_token, chat_id, f"⚠️ Character '{char_id}' contains spoilers. Use this command in private chat to view.", reply_to_message_id, business_connection_id)
        return
    
    effective_include_spoiler = include_spoiler and is_private
    
    name = character.get("name", "Unknown")
    original_name = character.get("original")
    char_id_clean = character.get("id", char_id)
    sex = character.get("sex", None)
    image = character.get("image", {}).get("url") if character.get("image") else None
    description = clean_description(character.get("description", ""), hide_spoilers=not effective_include_spoiler, vn_id=char_id_clean)
    
    gender_emoji = get_gender_emoji(sex)
    roles = list(character.get("_roles", set()))
    
    role_priority = {"main": 0, "primary": 1, "side": 2, "appears": 3}
    roles.sort(key=lambda r: role_priority.get(r, 4))
    
    role_display = []
    for role in roles:
        emoji = get_role_emoji(role)
        translated = translate_role(role)
        role_display.append(f"{emoji} {translated}")
    role_text = ", ".join(role_display)
    
    char_text_parts = []
    char_text_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
    if original_name:
        char_text_parts.append(f"Original name: {escape(original_name)}\n")
    char_text_parts.append(f"ID: <a href='{VNDB_URL}/{char_id_clean}'><code>{char_id_clean}</code></a>\n")
    char_text_parts.append(f"Role: {role_text}\n")
    
    details = get_character_details(char_id_clean)
    details_text = format_character_details(details)
    if details_text:
        char_text_parts.append(f"{details_text}\n")
    
    vns_info = character.get("_vns", [])
    if vns_info:
        sorted_vns = sorted(vns_info, key=lambda v: role_priority.get(v.get("role", "appears"), 4))
        unique_titles = {}
        for v in sorted_vns:
            title = v.get("title", "Unknown VN")
            vid = v.get("id", "")
            role = v.get("role", "appears")
            if title not in unique_titles:
                unique_titles[title] = {"id": vid, "role": role}
        
        if unique_titles:
            vn_list = []
            for title, info in unique_titles.items():
                vid = info["id"]
                role = info["role"]
                role_emoji = get_role_emoji(role)
                vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
            char_text_parts.append("VN:\n" + "\n".join(vn_list) + "\n")
    
    char_text_parts.append(f"\n<b>Description:</b>\n{description}")
    
    if has_text_spoiler and not effective_include_spoiler and is_private:
        char_text_parts.append(f"\n\n⚠️ <i>This character has hidden spoiler content. Use <code>/c {char_id_clean} -spoiler</code> in private chat to reveal.</i>")
    
    char_text = "".join(char_text_parts)
    
    needs_protect = (has_spoiler_level or (has_text_spoiler and effective_include_spoiler)) and is_private
    
    if image:
        if len(char_text) <= TELEGRAM_CAPTION_MAX_LENGTH:
            send_photo(bot_token, chat_id, image, char_text, reply_to_message_id, business_connection_id, needs_protect)
        else:
            caption_parts = []
            caption_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
            if original_name:
                caption_parts.append(f"Original name: {escape(original_name)}\n")
            caption_parts.append(f"ID: <a href='{VNDB_URL}/{char_id_clean}'><code>{char_id_clean}</code></a>\n")
            caption_parts.append(f"Role: {role_text}\n")
            
            if details_text:
                caption_parts.append(f"{details_text}\n")
            
            if vns_info:
                sorted_vns = sorted(vns_info, key=lambda v: role_priority.get(v.get("role", "appears"), 4))
                unique_titles = {}
                for v in sorted_vns:
                    title = v.get("title", "Unknown VN")
                    vid = v.get("id", "")
                    role = v.get("role", "appears")
                    if title not in unique_titles:
                        unique_titles[title] = {"id": vid, "role": role}
                
                if unique_titles:
                    vn_list = []
                    for title, info in unique_titles.items():
                        vid = info["id"]
                        role = info["role"]
                        role_emoji = get_role_emoji(role)
                        vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
                    caption_parts.append("VN:\n" + "\n".join(vn_list))
            
            if has_text_spoiler and not effective_include_spoiler and is_private:
                caption_parts.append(f"\n⚠️ <i>Hidden spoiler content</i>")
            
            caption_text = "".join(caption_parts)
            send_photo(bot_token, chat_id, image, caption_text, reply_to_message_id, business_connection_id, needs_protect)
            
            desc_text = f"<b>Description:</b>\n{description}"
            if has_text_spoiler and not effective_include_spoiler and is_private:
                desc_text += f"\n\n⚠️ <i>This character has hidden spoiler content. Use <code>/c {char_id_clean} -spoiler</code> in private chat to reveal.</i>"
            
            if len(desc_text) <= TELEGRAM_MAX_LENGTH:
                send_message(bot_token, chat_id, desc_text, reply_to_message_id, business_connection_id, needs_protect)
            else:
                while desc_text:
                    chunk = desc_text[:TELEGRAM_MAX_LENGTH]
                    send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id, needs_protect)
                    desc_text = desc_text[TELEGRAM_MAX_LENGTH:]
    else:
        if len(char_text) <= TELEGRAM_MAX_LENGTH:
            send_message(bot_token, chat_id, char_text, reply_to_message_id, business_connection_id, needs_protect)
        else:
            while char_text:
                chunk = char_text[:TELEGRAM_MAX_LENGTH]
                send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id, needs_protect)
                char_text = char_text[TELEGRAM_MAX_LENGTH:]
    
    if include_t:
        traits = get_character_traits(char_id_clean)
        spoiler_warning = check_trait_warnings(traits, effective_include_spoiler)
        traits_text, has_sexual = format_traits(traits, effective_include_spoiler, include_h)
        if traits_text:
            time.sleep(0.3)
            warning_msg = ""
            if has_sexual and not include_h:
                warning_msg = "🔞 There are sexual tags hidden, use -h to show"
            elif spoiler_warning:
                warning_msg = spoiler_warning
            
            final_text = f"<b>🏷️ Tags for {escape(name)}:</b>"
            if warning_msg:
                final_text += f"\n{warning_msg}"
            final_text += f"\n\n{traits_text}"
            send_message(bot_token, chat_id, final_text, reply_to_message_id, business_connection_id, needs_protect)

help_messages = {}

def send_help_message(bot_token, chat_id, message_id=None, business_connection_id=None):
    help_text = """Hello, I'm a bot created to search info in <a href="https://vndb.org/">Visual Novel Data Base</a>

I use the <a href="https://api.vndb.org/kana#post-character">VNDB Official API</a> to get the information, so, all the data I can provide is only thanks to all VNDB contributors and I only exist as a tool to get info without needing to open the site, using the official API.
(If you don't get it, this is a disclaimer, dum)"""

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔍 Search", "callback_data": "help_search"},
                {"text": "🆔 ID", "callback_data": "help_id"},
                {"text": "🎲 Random", "callback_data": "help_random"},
                {"text": "👥 Characters", "callback_data": "help_chara"}
            ]
        ]
    }
    
    if message_id:
        edit_message(bot_token, chat_id, message_id, help_text, reply_markup)
    else:
        msg_id = send_message(bot_token, chat_id, help_text, None, business_connection_id, False, reply_markup)
        if msg_id:
            help_messages[(chat_id, msg_id)] = "main"

def send_help_search(bot_token, chat_id, message_id, business_connection_id=None):
    text = """You can search using the command /s and using a part or the complete name you want.
For example, if you want to search "Minna de Nyan Nyan" you can use the obvious way:
/s Minna de Nyan Nyan

But, if you put:
/s Minna de

You can have the same result.
You normally will get the first 5 results that you get if you search normally on the VNDB website.

The information you receive is:
- The Visual Novel Main Cover
- Name
- ID of the novel
- Average Time (If exists)
- Length Time (If exists)
- Synopsis (If exists)

Extra:
You can use the argument -l to limit or expand your search
The example mentioned before, "/s Minna de", gives you more than 1 result. If you are sure that the first result is the one you want, just do:
/s Minna de -l 1

Also, if you want to see more than 5 results, just put -l and a number higher than 5."""

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔍 Search", "callback_data": "help_search"},
                {"text": "🆔 ID", "callback_data": "help_id"},
                {"text": "🎲 Random", "callback_data": "help_random"},
                {"text": "👥 Characters", "callback_data": "help_chara"}
            ]
        ]
    }
    
    edit_message(bot_token, chat_id, message_id, text, reply_markup)
    help_messages[(chat_id, message_id)] = "search"

def send_help_id(bot_token, chat_id, message_id, business_connection_id=None):
    text = """The command /id makes a specific search for one and only one novel, using its ID.

Going back to the same example, "Minna de Nyan Nyan", this novel has the ID v1, so you can see its info with:
/id v1

You receive the same info as with the search command.

Extra:
You can add -t if you want to see the tags of the novel. Tags are auto-sorted by their relevance number. Also, I don't know if I can make this work in the future, but for now, I can't hide spoiler tags, so be careful.

Let me let you know that the reason I don't add the -t function in /s is that I don't want to break rate limits. Can I? I can. Do I want to? I don't want to."""

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔍 Search", "callback_data": "help_search"},
                {"text": "🆔 ID", "callback_data": "help_id"},
                {"text": "🎲 Random", "callback_data": "help_random"},
                {"text": "👥 Characters", "callback_data": "help_chara"}
            ]
        ]
    }
    
    edit_message(bot_token, chat_id, message_id, text, reply_markup)
    help_messages[(chat_id, message_id)] = "id"

def send_help_random(bot_token, chat_id, message_id, business_connection_id=None):
    text = """Using /r you can get a random VN, just for fun.
...
That's all, it's just a funny command."""

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔍 Search", "callback_data": "help_search"},
                {"text": "🆔 ID", "callback_data": "help_id"},
                {"text": "🎲 Random", "callback_data": "help_random"},
                {"text": "👥 Characters", "callback_data": "help_chara"}
            ]
        ]
    }
    
    edit_message(bot_token, chat_id, message_id, text, reply_markup)
    help_messages[(chat_id, message_id)] = "random"

def send_help_chara(bot_token, chat_id, message_id, business_connection_id=None):
    text = """You can use the /c command to search characters. This is the biggest command for the moment (?) because you can use it in 3 forms.

1- Search by Name:
/c Name Character

Searches and gives you the first 5 results. It's the same as /s but with characters. The same way, you can use -l here to increase/decrease search results.

2- Search by Character ID:
/c CharaID

Everything on VNDB has an ID, so if you put the character ID, you obviously get their info.

3- Search by VN ID:
/c VNID

You can get the list of characters in a novel using the novel ID. Normally you only get Protagonists and Main Characters, but you can get more with arguments.

Information you can get:
- Character Picture (If exists)
- Name of Character
- Original Name (If exists, usually Japanese)
- Character ID
- Character Gender
- Height (If exists)
- Weight (If exists)
- 3 Sizes (If exists)
- Birthday (If exists)
- Character Description (Can be limited)

Extra:
-all : You can use this if you use method 3 to see all characters (not only main/primary)
-t : You can use this to see character tags.
-h : You can use this to see sexual tags on the character.
-spoiler : You can use this to see a complete description in case some spoiler part was deleted, and to see spoiler and lie tags

Note:
Spoilers are banned from groups.
You cannot use the argument -spoiler in groups. Characters that are considered spoilers are not shown either. There is no way to see them in groups. You won't have problems seeing them in private chat with the bot; spoilers are only banned in groups. However, DM messages will have Telegram Protect Content, which means you cannot resend the message or take a screenshot."""

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔍 Search", "callback_data": "help_search"},
                {"text": "🆔 ID", "callback_data": "help_id"},
                {"text": "🎲 Random", "callback_data": "help_random"},
                {"text": "👥 Characters", "callback_data": "help_chara"}
            ]
        ]
    }
    
    edit_message(bot_token, chat_id, message_id, text, reply_markup)
    help_messages[(chat_id, message_id)] = "chara"

def format_vn_info(vn, include_relations=True, include_editions=True):
    title = vn.get("title", "Unknown")
    vn_id = vn.get("id", "")
    description = clean_description(vn.get("description", ""), hide_spoilers=False)
    released = vn.get("released", "")
    
    developers = vn.get("developers", [])
    if developers:
        dev_names = [d.get("name", "Unknown") for d in developers]
        devs_text = f"Developers: {', '.join(dev_names)}"
    else:
        devs_text = "Developers: Unknown"
    
    full_text_parts = []
    full_text_parts.append(f"<b>{escape(title)}</b>\n")
    full_text_parts.append(f"{devs_text}\n")
    full_text_parts.append(f"ID: <a href='{VNDB_URL}/{vn_id}'><code>{vn_id}</code></a>\n")
    if released:
        full_text_parts.append(f"Released: {released}\n")
    full_text_parts.append(f"Length: {format_minutes(vn)}\n\n")
    
    if include_relations:
        relations = vn.get("relations", [])
        if relations:
            official_relations = []
            for rel in relations:
                if rel.get("relation_official", False):
                    official_relations.append(rel)
            
            if official_relations:
                full_text_parts.append("<b>Related VNs:</b>\n")
                for rel in official_relations:
                    rel_title = rel.get("title", "Unknown")
                    rel_id = rel.get("id", "")
                    rel_type = rel.get("relation", "")
                    rel_emoji = get_relation_emoji(rel_type)
                    rel_name = get_relation_name(rel_type)
                    full_text_parts.append(f"{rel_emoji} {rel_name}: {escape(rel_title)} (<a href='{VNDB_URL}/{rel_id}'><code>{rel_id}</code></a>)\n")
                full_text_parts.append("\n")
    
    if include_editions:
        editions = vn.get("editions", [])
        if editions:
            official_langs = []
            fan_langs = []
            seen_official = set()
            seen_fan = set()
            
            for ed in editions:
                lang = ed.get("lang", "")
                if not lang:
                    continue
                official = ed.get("official", False)
                if official:
                    if lang not in seen_official:
                        official_langs.append(lang)
                        seen_official.add(lang)
                else:
                    if lang not in seen_fan:
                        fan_langs.append(lang)
                        seen_fan.add(lang)
            
            if official_langs:
                full_text_parts.append("<b>Available Translations:</b>\n")
                full_text_parts.append("<b>Official:</b> ")
                flags = []
                for lang in sorted(official_langs):
                    flag = get_language_flag(lang)
                    if flag == "🏳️":
                        flags.append(lang)
                    else:
                        flags.append(f"{flag}")
                full_text_parts.append(", ".join(flags))
                full_text_parts.append("\n")
            
            if fan_langs:
                if not official_langs:
                    full_text_parts.append("<b>Available Translations:</b>\n")
                full_text_parts.append("<b>Fan made:</b> ")
                flags = []
                for lang in sorted(fan_langs):
                    flag = get_language_flag(lang)
                    if flag == "🏳️":
                        flags.append(lang)
                    else:
                        flags.append(f"{flag}")
                full_text_parts.append(", ".join(flags))
                full_text_parts.append("\n")
            
            if official_langs or fan_langs:
                full_text_parts.append("\n")
    
    full_text_parts.append(f"<b>Sinopsis:</b>\n{description}")
    
    return "".join(full_text_parts)

def process_command(bot_token, chat_id, text, user_id, is_business=False, business_connection_id=None, reply_to_message_id=None, message_id=None):
    global BOT_USER_ID, running
    if BOT_USER_ID is None:
        BOT_USER_ID = get_bot_user_id(bot_token)
    
    if text.startswith("/chat "):
        chat_input = text[6:].strip()
        result = get_chat_info(bot_token, chat_input)
        send_message(bot_token, chat_id, f"Chat info for {chat_input}: {result}", reply_to_message_id, business_connection_id)
    elif text.startswith("/help"):
        send_help_message(bot_token, chat_id, None, business_connection_id)
    elif text.startswith("/s "):
        command_text = text[3:].strip()
        
        limit = 5
        name = command_text
        
        if " -l " in command_text:
            parts = command_text.split(" -l ")
            name = parts[0].strip()
            try:
                limit = int(parts[1].strip())
                if limit < 1:
                    limit = 1
            except:
                limit = 5
        
        searching_msg_id = send_message(bot_token, chat_id, f"Buscando: {name} (límite: {limit})", reply_to_message_id, business_connection_id)
        
        results = search_vn(name, limit)
        
        if searching_msg_id:
            url = f"{TELEGRAM_API_URL}{bot_token}/deleteMessage"
            payload = {"chat_id": chat_id, "message_id": searching_msg_id}
            if business_connection_id:
                payload["business_connection_id"] = business_connection_id
            try:
                requests.post(url, json=payload, timeout=10)
            except:
                pass
        
        if not results:
            send_message(bot_token, chat_id, "No results", reply_to_message_id, business_connection_id)
            return
        
        for vn in results:
            if not running:
                break
            vn_id = vn.get("id")
            image = vn.get("image", {}).get("url") if vn.get("image") else None
            
            full_text = format_vn_info(vn, True, True)
            
            reply_markup = {
                "inline_keyboard": [
                    [{"text": "📸 Show Screenshots", "callback_data": f"screenshots_{vn_id}"}]
                ]
            }
            
            if image:
                if len(full_text) <= TELEGRAM_CAPTION_MAX_LENGTH:
                    msg_id = send_photo(bot_token, chat_id, image, full_text, reply_to_message_id, business_connection_id, False, reply_markup)
                else:
                    caption_parts = []
                    title = vn.get("title", "Unknown")
                    devs_text = "Developers: " + ", ".join([d.get("name", "Unknown") for d in vn.get("developers", [])]) if vn.get("developers") else "Developers: Unknown"
                    released = vn.get("released", "")
                    
                    caption_parts.append(f"<b>{escape(title)}</b>\n")
                    caption_parts.append(f"{devs_text}\n")
                    caption_parts.append(f"ID: <a href='{VNDB_URL}/{vn_id}'><code>{vn_id}</code></a>\n")
                    if released:
                        caption_parts.append(f"Released: {released}\n")
                    caption_parts.append(f"Length: {format_minutes(vn)}\n\n")
                    
                    relations = vn.get("relations", [])
                    if relations:
                        official_relations = []
                        for rel in relations:
                            if rel.get("relation_official", False):
                                official_relations.append(rel)
                        
                        if official_relations:
                            caption_parts.append("<b>Related VNs:</b>\n")
                            for rel in official_relations:
                                rel_title = rel.get("title", "Unknown")
                                rel_id = rel.get("id", "")
                                rel_type = rel.get("relation", "")
                                rel_emoji = get_relation_emoji(rel_type)
                                rel_name = get_relation_name(rel_type)
                                caption_parts.append(f"{rel_emoji} {rel_name}: {escape(rel_title)} (<a href='{VNDB_URL}/{rel_id}'><code>{rel_id}</code></a>)\n")
                            caption_parts.append("\n")
                    
                    editions = vn.get("editions", [])
                    if editions:
                        official_langs = []
                        fan_langs = []
                        seen_official = set()
                        seen_fan = set()
                        
                        for ed in editions:
                            lang = ed.get("lang", "")
                            if not lang:
                                continue
                            official = ed.get("official", False)
                            if official:
                                if lang not in seen_official:
                                    official_langs.append(lang)
                                    seen_official.add(lang)
                            else:
                                if lang not in seen_fan:
                                    fan_langs.append(lang)
                                    seen_fan.add(lang)
                        
                        if official_langs:
                            caption_parts.append("<b>Available Translations:</b>\n")
                            caption_parts.append("<b>Official:</b> ")
                            flags = []
                            for lang in sorted(official_langs):
                                flag = get_language_flag(lang)
                                if flag == "🏳️":
                                    flags.append(lang)
                                else:
                                    flags.append(f"{flag}")
                            caption_parts.append(", ".join(flags))
                            caption_parts.append("\n")
                        
                        if fan_langs:
                            if not official_langs:
                                caption_parts.append("<b>Available Translations:</b>\n")
                            caption_parts.append("<b>Fan made:</b> ")
                            flags = []
                            for lang in sorted(fan_langs):
                                flag = get_language_flag(lang)
                                if flag == "🏳️":
                                    flags.append(lang)
                                else:
                                    flags.append(f"{flag}")
                            caption_parts.append(", ".join(flags))
                            caption_parts.append("\n")
                    
                    caption_text = "".join(caption_parts)
                    
                    msg_id = send_photo(bot_token, chat_id, image, caption_text, reply_to_message_id, business_connection_id, False, reply_markup)
                    
                    sinopsis_text = f"<b>Sinopsis:</b>\n{clean_description(vn.get('description', ''), hide_spoilers=False)}"
                    if len(sinopsis_text) <= TELEGRAM_MAX_LENGTH:
                        send_message(bot_token, chat_id, sinopsis_text, reply_to_message_id, business_connection_id)
                    else:
                        while sinopsis_text:
                            chunk = sinopsis_text[:TELEGRAM_MAX_LENGTH]
                            send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id)
                            sinopsis_text = sinopsis_text[TELEGRAM_MAX_LENGTH:]
            else:
                msg_id = send_message(bot_token, chat_id, full_text, reply_to_message_id, business_connection_id, False, reply_markup)
            
            time.sleep(0.5)
            
            if not hasattr(process_command, 'pending_screenshot_requests'):
                process_command.pending_screenshot_requests = {}
            process_command.pending_screenshot_requests[(chat_id, msg_id)] = {
                "vn_id": vn_id,
                "sent": False
            }
            
            time.sleep(0.5)
    
    elif text.startswith("/id"):
        parts = text.split()
        if len(parts) < 2:
            send_message(bot_token, chat_id, "Usage: /id VN_ID [-t] [-chat @username]", reply_to_message_id, business_connection_id)
            return
        
        vn_id = parts[1].strip()
        include_tags = False
        target_chat = None
        
        if len(parts) >= 3:
            i = 2
            while i < len(parts):
                arg = parts[i].lower()
                if arg == "-t":
                    include_tags = True
                elif arg == "-chat" and i + 1 < len(parts):
                    target_chat = parts[i + 1].strip()
                    i += 1
                i += 1
        
        if target_chat:
            if not target_chat.startswith('@'):
                target_chat = '@' + target_chat
            
            target_chat_id = get_chat_id_by_username(bot_token, target_chat)
            if not target_chat_id:
                send_message(bot_token, chat_id, f"Could not find chat: {target_chat}", reply_to_message_id, business_connection_id)
                return
            
            chat_info = get_chat_info(bot_token, target_chat)
            if chat_info != "Canal" and chat_info != "Supergrupo":
                send_message(bot_token, chat_id, f"{target_chat} is not a channel or supergroup", reply_to_message_id, business_connection_id)
                return
            
            user_can_post = check_admin_permission(bot_token, target_chat_id, user_id, "can_post_messages")
            bot_can_post = check_admin_permission(bot_token, target_chat_id, BOT_USER_ID, "can_post_messages")
            
            if not user_can_post:
                send_message(bot_token, chat_id, "You don't have permission to post messages in that channel", reply_to_message_id, business_connection_id)
                return
            
            if not bot_can_post:
                send_message(bot_token, chat_id, "Bot doesn't have permission to post messages in that channel", reply_to_message_id, business_connection_id)
                return
            
            send_target = target_chat_id
            reply_target = None
        else:
            send_target = chat_id
            reply_target = reply_to_message_id
        
        searching_msg_id = None
        if not target_chat:
            searching_msg_id = send_message(bot_token, chat_id, f"Buscando ID: {vn_id}", reply_to_message_id, business_connection_id)
        
        vn = search_by_id(vn_id)
        
        if searching_msg_id:
            url = f"{TELEGRAM_API_URL}{bot_token}/deleteMessage"
            payload = {"chat_id": chat_id, "message_id": searching_msg_id}
            if business_connection_id:
                payload["business_connection_id"] = business_connection_id
            try:
                requests.post(url, json=payload, timeout=10)
            except:
                pass
        
        if not vn:
            send_message(bot_token, chat_id, "ID not found", reply_to_message_id, business_connection_id)
            return
        
        full_text = format_vn_info(vn, True, True)
        
        reply_markup = {
            "inline_keyboard": [
                [{"text": "📸 Show Screenshots", "callback_data": f"screenshots_{vn_id}"}]
            ]
        }
        
        image = vn.get("image", {}).get("url") if vn.get("image") else None
        
        if image:
            if len(full_text) <= TELEGRAM_CAPTION_MAX_LENGTH:
                msg_id = send_photo(bot_token, send_target, image, full_text, reply_target, business_connection_id, False, reply_markup)
            else:
                title = vn.get("title", "Unknown")
                devs_text = "Developers: " + ", ".join([d.get("name", "Unknown") for d in vn.get("developers", [])]) if vn.get("developers") else "Developers: Unknown"
                released = vn.get("released", "")
                
                caption_parts = []
                caption_parts.append(f"<b>{escape(title)}</b>\n")
                caption_parts.append(f"{devs_text}\n")
                caption_parts.append(f"ID: <a href='{VNDB_URL}/{vn_id}'><code>{vn_id}</code></a>\n")
                if released:
                    caption_parts.append(f"Released: {released}\n")
                caption_parts.append(f"Length: {format_minutes(vn)}\n\n")
                
                relations = vn.get("relations", [])
                if relations:
                    official_relations = []
                    for rel in relations:
                        if rel.get("relation_official", False):
                            official_relations.append(rel)
                    
                    if official_relations:
                        caption_parts.append("<b>Related VNs:</b>\n")
                        for rel in official_relations:
                            rel_title = rel.get("title", "Unknown")
                            rel_id = rel.get("id", "")
                            rel_type = rel.get("relation", "")
                            rel_emoji = get_relation_emoji(rel_type)
                            rel_name = get_relation_name(rel_type)
                            caption_parts.append(f"{rel_emoji} {rel_name}: {escape(rel_title)} (<a href='{VNDB_URL}/{rel_id}'><code>{rel_id}</code></a>)\n")
                        caption_parts.append("\n")
                
                editions = vn.get("editions", [])
                if editions:
                    official_langs = []
                    fan_langs = []
                    seen_official = set()
                    seen_fan = set()
                    
                    for ed in editions:
                        lang = ed.get("lang", "")
                        if not lang:
                            continue
                        official = ed.get("official", False)
                        if official:
                            if lang not in seen_official:
                                official_langs.append(lang)
                                seen_official.add(lang)
                        else:
                            if lang not in seen_fan:
                                fan_langs.append(lang)
                                seen_fan.add(lang)
                    
                    if official_langs:
                        caption_parts.append("<b>Available Translations:</b>\n")
                        caption_parts.append("<b>Official:</b> ")
                        flags = []
                        for lang in sorted(official_langs):
                            flag = get_language_flag(lang)
                            if flag == "🏳️":
                                flags.append(lang)
                            else:
                                flags.append(f"{flag}")
                        caption_parts.append(", ".join(flags))
                        caption_parts.append("\n")
                    
                    if fan_langs:
                        if not official_langs:
                            caption_parts.append("<b>Available Translations:</b>\n")
                        caption_parts.append("<b>Fan made:</b> ")
                        flags = []
                        for lang in sorted(fan_langs):
                            flag = get_language_flag(lang)
                            if flag == "🏳️":
                                flags.append(lang)
                            else:
                                flags.append(f"{flag}")
                        caption_parts.append(", ".join(flags))
                        caption_parts.append("\n")
                
                caption_text = "".join(caption_parts)
                
                msg_id = send_photo(bot_token, send_target, image, caption_text, reply_target, business_connection_id, False, reply_markup)
                
                sinopsis_text = f"<b>Sinopsis:</b>\n{clean_description(vn.get('description', ''), hide_spoilers=False)}"
                if len(sinopsis_text) <= TELEGRAM_MAX_LENGTH:
                    send_message(bot_token, send_target, sinopsis_text, reply_target, business_connection_id)
                else:
                    while sinopsis_text:
                        chunk = sinopsis_text[:TELEGRAM_MAX_LENGTH]
                        send_message(bot_token, send_target, chunk, reply_target, business_connection_id)
                        sinopsis_text = sinopsis_text[TELEGRAM_MAX_LENGTH:]
        else:
            msg_id = send_message(bot_token, send_target, full_text, reply_target, business_connection_id, False, reply_markup)
        
        if include_tags:
            tags = get_vn_tags(vn_id)
            tags_text = format_vn_tags(tags, include_spoiler=False)
            if tags_text:
                tags_message = f"<b>Tags:</b>\n{tags_text}"
                send_message(bot_token, send_target, tags_message, reply_target, business_connection_id)
        
        if target_chat:
            send_message(bot_token, chat_id, f"✓ Published to {target_chat}", reply_to_message_id, business_connection_id)
        
        if not target_chat:
            if not hasattr(process_command, 'pending_screenshot_requests'):
                process_command.pending_screenshot_requests = {}
            process_command.pending_screenshot_requests[(chat_id, msg_id)] = {
                "vn_id": vn_id,
                "sent": False
            }
    
    elif text.startswith("/r"):
        max_id = get_max_vn_id()
        random_num = random.randint(1, max_id)
        random_vn_id = f"v{random_num}"
        
        process_command(bot_token, chat_id, f"/id {random_vn_id}", user_id, is_business, business_connection_id, reply_to_message_id, message_id)
    
    elif text.startswith("/c"):
        command_text = text[3:].strip()
        
        if not command_text:
            send_message(bot_token, chat_id, "Usage: /c NAME or /c VNID or /c CID [-all] [-spoiler] [-t] [-h] or /c NAME -l NUMBER", reply_to_message_id, business_connection_id)
            if message_id:
                set_reaction(bot_token, chat_id, message_id, "❓", business_connection_id)
            return
        
        parts = command_text.split()
        target = parts[0]
        
        limit = 5
        include_all = False
        include_spoiler = False
        include_t = False
        include_h = False
        
        for i in range(1, len(parts)):
            arg = parts[i].lower()
            if arg == "-all":
                include_all = True
            elif arg == "-spoiler":
                include_spoiler = True
            elif arg == "-t":
                include_t = True
            elif arg == "-h":
                include_h = True
            elif arg == "-l" and i + 1 < len(parts):
                try:
                    limit = int(parts[i + 1])
                    if limit < 1:
                        limit = 1
                except:
                    pass
        
        if target.startswith('c') or target.startswith('v') or (target.isdigit() and len(target) < 7):
            if target.startswith('c'):
                send_single_character(bot_token, chat_id, target, include_spoiler, include_h, include_t, reply_to_message_id, business_connection_id)
            elif target.startswith('v'):
                send_character_info(bot_token, chat_id, target, include_all, include_spoiler, include_t, reply_to_message_id, business_connection_id)
            elif target.isdigit():
                send_single_character(bot_token, chat_id, target, include_spoiler, include_h, include_t, reply_to_message_id, business_connection_id)
            else:
                send_character_info(bot_token, chat_id, target, include_all, include_spoiler, include_t, reply_to_message_id, business_connection_id)
            return
        
        search_name = command_text
        if " -l " in command_text:
            search_name = command_text.split(" -l ")[0].strip()
        else:
            for arg in parts:
                if arg.startswith('-'):
                    search_name = command_text.replace(arg, "").strip()
        
        searching_msg_id = send_message(bot_token, chat_id, f"Buscando personajes: {search_name} (límite: {limit})", reply_to_message_id, business_connection_id)
        
        characters = search_characters_general(search_name, "name", limit)
        
        if searching_msg_id:
            url = f"{TELEGRAM_API_URL}{bot_token}/deleteMessage"
            payload = {"chat_id": chat_id, "message_id": searching_msg_id}
            if business_connection_id:
                payload["business_connection_id"] = business_connection_id
            try:
                requests.post(url, json=payload, timeout=10)
            except:
                pass
        
        is_private = is_private_chat(chat_id)
        
        if characters:
            filtered_chars = []
            filtered_spoilers = 0
            
            for char in characters:
                if not is_private and char.get("_max_spoiler", 0) > 0:
                    filtered_spoilers += 1
                    continue
                filtered_chars.append(char)
            
            if filtered_spoilers > 0 and not is_private:
                send_message(bot_token, chat_id, f"⚠️ {filtered_spoilers} character(s) with spoilers were filtered out. Use in private chat to see them.", reply_to_message_id, business_connection_id)
            
            characters = filtered_chars
        
        if not characters:
            send_message(bot_token, chat_id, f"No se encontraron personajes para: {search_name}", reply_to_message_id, business_connection_id)
            return
        
        for char in characters:
            if not running:
                break
            char_id = char.get("id")
            name = char.get("name", "Unknown")
            original_name = char.get("original")
            sex = char.get("sex", None)
            image = char.get("image", {}).get("url") if char.get("image") else None
            description = clean_description(char.get("description", ""), hide_spoilers=False)
            
            gender_emoji = get_gender_emoji(sex)
            
            roles = set()
            vns_info = []
            for vn_entry in char.get("vns", []):
                role = vn_entry.get("role", "")
                title = vn_entry.get("title", "")
                vid = vn_entry.get("id", "")
                if role:
                    roles.add(role.lower())
                    vns_info.append({"role": role.lower(), "title": title, "id": vid})
            
            role_display = []
            for role in sorted(roles):
                emoji = get_role_emoji(role)
                translated = translate_role(role)
                role_display.append(f"{emoji} {translated}")
            role_text = ", ".join(role_display) if role_display else "Role: Unknown"
            
            details = {
                "height": char.get("height"),
                "weight": char.get("weight"),
                "blood_type": char.get("blood_type"),
                "bust": char.get("bust"),
                "waist": char.get("waist"),
                "hips": char.get("hips"),
                "cup": char.get("cup"),
                "age": char.get("age"),
                "birthday": char.get("birthday")
            }
            details_text = format_character_details(details)
            
            full_text_parts = []
            full_text_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
            if original_name:
                full_text_parts.append(f"Original name: {escape(original_name)}\n")
            full_text_parts.append(f"ID: <a href='{VNDB_URL}/{char_id}'><code>{char_id}</code></a>\n")
            full_text_parts.append(f"Role: {role_text}\n")
            
            if details_text:
                full_text_parts.append(f"{details_text}\n")
            
            if vns_info:
                unique_titles = {}
                for v in vns_info:
                    title = v.get("title", "Unknown VN")
                    vid = v.get("id", "")
                    role = v.get("role", "appears")
                    if title not in unique_titles:
                        unique_titles[title] = {"id": vid, "role": role}
                
                if unique_titles:
                    vn_list = []
                    for title, info in unique_titles.items():
                        vid = info["id"]
                        role = info["role"]
                        role_emoji = get_role_emoji(role)
                        vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
                    full_text_parts.append("VN:\n" + "\n".join(vn_list) + "\n")
            
            full_text_parts.append(f"\n<b>Description:</b>\n{description}")
            
            full_text = "".join(full_text_parts)
            
            if image:
                if len(full_text) <= TELEGRAM_CAPTION_MAX_LENGTH:
                    send_photo(bot_token, chat_id, image, full_text, reply_to_message_id, business_connection_id)
                else:
                    caption_parts = []
                    caption_parts.append(f"<b>{gender_emoji} {escape(name)}</b>\n")
                    if original_name:
                        caption_parts.append(f"Original name: {escape(original_name)}\n")
                    caption_parts.append(f"ID: <a href='{VNDB_URL}/{char_id}'><code>{char_id}</code></a>\n")
                    caption_parts.append(f"Role: {role_text}\n")
                    
                    if details_text:
                        caption_parts.append(f"{details_text}\n")
                    
                    if vns_info:
                        unique_titles = {}
                        for v in vns_info:
                            title = v.get("title", "Unknown VN")
                            vid = v.get("id", "")
                            role = v.get("role", "appears")
                            if title not in unique_titles:
                                unique_titles[title] = {"id": vid, "role": role}
                        
                        if unique_titles:
                            vn_list = []
                            for title, info in unique_titles.items():
                                vid = info["id"]
                                role = info["role"]
                                role_emoji = get_role_emoji(role)
                                vn_list.append(f'{role_emoji} <a href="{VNDB_URL}/{vid}">{escape(title)}</a> (<code>{vid}</code>)')
                            caption_parts.append("VN:\n" + "\n".join(vn_list))
                    
                    caption_text = "".join(caption_parts)
                    send_photo(bot_token, chat_id, image, caption_text, reply_to_message_id, business_connection_id)
                    
                    desc_text = f"<b>Description:</b>\n{description}"
                    if len(desc_text) <= TELEGRAM_MAX_LENGTH:
                        send_message(bot_token, chat_id, desc_text, reply_to_message_id, business_connection_id)
                    else:
                        while desc_text:
                            chunk = desc_text[:TELEGRAM_MAX_LENGTH]
                            send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id)
                            desc_text = desc_text[TELEGRAM_MAX_LENGTH:]
            else:
                if len(full_text) <= TELEGRAM_MAX_LENGTH:
                    send_message(bot_token, chat_id, full_text, reply_to_message_id, business_connection_id)
                else:
                    while full_text:
                        chunk = full_text[:TELEGRAM_MAX_LENGTH]
                        send_message(bot_token, chat_id, chunk, reply_to_message_id, business_connection_id)
                        full_text = full_text[TELEGRAM_MAX_LENGTH:]
            
            time.sleep(0.5)

def get_updates(bot_token, offset=None):
    url = f"{TELEGRAM_API_URL}{bot_token}/getUpdates"
    params = {"timeout": 5, "offset": offset} if offset else {"timeout": 5}
    try:
        response = requests.get(url, params=params, timeout=10)
        data = response.json()
        return data.get("result", [])
    except:
        return []

def main():
    global BOT_USER_ID, running, processed_callbacks
    
    signal.signal(signal.SIGINT, signal_handler)
    
    if len(sys.argv) != 3 or sys.argv[1] != "-t":
        print("Usage: python bot.py -t BOT_TOKEN")
        sys.exit(1)
    
    bot_token = sys.argv[2]
    BOT_USER_ID = get_bot_user_id(bot_token)
    
    set_my_commands(bot_token)
    
    last_update_id = None
    processed_ids = set()
    processed_callbacks = set()
    
    print("✅ Bot iniciado correctamente. Presiona Ctrl+C para detenerlo.")
    
    while running:
        updates = get_updates(bot_token, last_update_id)
        
        for update in updates:
            if not running:
                break
                
            update_id = update.get("update_id")
            
            if update_id in processed_ids:
                continue
            
            msg = update.get("message")
            business_msg = update.get("business_message")
            callback_query = update.get("callback_query")
            
            if callback_query:
                callback_id = callback_query.get("id")
                data = callback_query.get("data")
                message = callback_query.get("message")
                chat_id = message.get("chat", {}).get("id")
                message_id = message.get("message_id")
                business_connection_id = callback_query.get("business_connection_id")
                
                callback_key = f"{callback_id}"
                if callback_key in processed_callbacks:
                    continue
                processed_callbacks.add(callback_key)
                
                if len(processed_callbacks) > 1000:
                    processed_callbacks = set(list(processed_callbacks)[-500:])
                
                if data and data.startswith("screenshots_"):
                    vn_id = data.replace("screenshots_", "")
                    edit_message(bot_token, chat_id, message_id, message.get("text", ""), None)
                    send_screenshots(bot_token, chat_id, vn_id, None, business_connection_id, message_id)
                
                elif data == "help_search":
                    send_help_search(bot_token, chat_id, message_id, business_connection_id)
                elif data == "help_id":
                    send_help_id(bot_token, chat_id, message_id, business_connection_id)
                elif data == "help_random":
                    send_help_random(bot_token, chat_id, message_id, business_connection_id)
                elif data == "help_chara":
                    send_help_chara(bot_token, chat_id, message_id, business_connection_id)
                
                url = f"{TELEGRAM_API_URL}{bot_token}/answerCallbackQuery"
                try:
                    requests.post(url, json={"callback_query_id": callback_id, "cache_time": 60}, timeout=5)
                except:
                    pass
                
                continue
            
            if msg:
                chat_id = msg.get("chat", {}).get("id")
                text = msg.get("text", "")
                user_id = msg.get("from", {}).get("id")
                reply_to_message_id = msg.get("reply_to_message", {}).get("message_id") if msg.get("reply_to_message") else None
                message_id = msg.get("message_id")
                if chat_id and text and user_id:
                    process_command(bot_token, chat_id, text, user_id, is_business=False, reply_to_message_id=reply_to_message_id, message_id=message_id)
            
            elif business_msg:
                chat_id = business_msg.get("chat", {}).get("id")
                text = business_msg.get("text", "")
                user_id = business_msg.get("from", {}).get("id")
                business_connection_id = business_msg.get("business_connection_id")
                reply_to_message_id = business_msg.get("reply_to_message", {}).get("message_id") if business_msg.get("reply_to_message") else None
                message_id = business_msg.get("message_id")
                if chat_id and text and business_connection_id and user_id:
                    process_command(bot_token, chat_id, text, user_id, is_business=True, business_connection_id=business_connection_id, reply_to_message_id=reply_to_message_id, message_id=message_id)
            
            processed_ids.add(update_id)
            
            if last_update_id is None or update_id >= last_update_id:
                last_update_id = update_id + 1
        
        time.sleep(0.5)
    
    print("🛑 Bot detenido correctamente.")

if __name__ == "__main__":
    main()
