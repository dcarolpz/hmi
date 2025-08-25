import pygame
import math
import re
import os
import pyttsx3
from transformers import AutoTokenizer, GPT2LMHeadModel
import torch
from gtts import gTTS
import io

# ======== CLASES DE ESTADO ========
class KeyboardState:
    def __init__(self):
        self.style = 'circular'
        self.zones = {
            'circular': ['predicciones', 'inner', 'outer', 'extra', 'config'],
            'traditional': ['extra', 'letras_fila3', 'letras_fila2', 'letras_fila1', 'inner','predicciones', 'config']
        } 
        self.current_zone_idx = 2
        self.selections = {
            'circular': {zone: 0 for zone in self.zones['circular']},
            'traditional': {zone: 0 for zone in self.zones['traditional']}
        }
        
    def current_zones(self):
        return self.zones[self.style]
    
    def current_zone(self):
        return self.current_zones()[self.current_zone_idx]
    
    def current_selection(self):
        return self.selections[self.style][self.current_zone()]
    
    def reset_selections(self):
        for zone in self.selections[self.style]:
            self.selections[self.style][zone] = 0

# ======== CONFIGURACIÓN DEL PREDICTOR DE TEXTO ========
text_prediction_enabled = True
model_name = "flax-community/gpt-2-spanish"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = GPT2LMHeadModel.from_pretrained(model_name)
model.eval()

palabras_file = "palabras_sinrep.txt"
palabras_temporales_file = "palabras_temporales.txt"
initial_words = ["Hola", "Quiero", "Necesito"]

if not os.path.exists(palabras_file):
    open(palabras_file, "w", encoding="utf-8").close()

if not os.path.exists(palabras_temporales_file):
    open(palabras_temporales_file, "w", encoding="utf-8").close()

with open(palabras_file, "r", encoding="utf-8") as f:
    spanish_words = [line.strip().lower() for line in f if line.strip()]

palabras_temporales = {}
with open(palabras_temporales_file, "r", encoding="utf-8") as f:
    for line in f:
        if ":" in line:
            palabra, count = line.strip().split(":")
            palabras_temporales[palabra.lower()] = int(count)

def is_valid_word(word):
    return bool(re.match(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑüÜ]+$', word))

def get_autocomplete_suggestions(prefix, max_suggestions=3):
    global text_prediction_enabled
    if not text_prediction_enabled:
        return []
    prefix = prefix.lower()
    suggestions = [w for w in spanish_words if w.startswith(prefix)]
    return suggestions[:max_suggestions]

def get_next_word_suggestions(text, max_suggestions=3):
    global text_prediction_enabled
    if not text_prediction_enabled:
        return []
    inputs = tokenizer(text, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
    
    logits = outputs.logits[0, -1, :]
    top_k = 1000
    top_k_indices = torch.topk(logits, top_k).indices

    suggestions = []
    for idx in top_k_indices:
        token_str = tokenizer.decode([idx.item()])
        if token_str.startswith(" "):
            word = token_str.strip()
            if is_valid_word(word) and word not in suggestions:
                suggestions.append(word)
                if len(suggestions) == max_suggestions:
                    break
    return suggestions

def guardar_nueva_palabra(word):
    word = word.lower().strip()
    
    if not word or not is_valid_word(word):
        return
        
    if word in spanish_words:
        return

    if word in palabras_temporales:
        palabras_temporales[word] += 1
    else:
        palabras_temporales[word] = 1

    if palabras_temporales[word] >= 3:
        spanish_words.append(word)
        with open(palabras_file, "a", encoding="utf-8") as f:
            f.write(word + "\n")
        del palabras_temporales[word]
        
    with open(palabras_temporales_file, "w", encoding="utf-8") as f:
        for w, count in palabras_temporales.items():
            f.write(f"{w}:{count}\n")

# ======== CONFIGURACIÓN DE PYGAME ========
typed_text = ""
caps_active = False
shift_active = False
zoom_factor = 1.0

def speak_spanish(text
                  ):
    if not text or text.isspace():
        return
    
    try:
        voice_mixer = pygame.mixer
        if not voice_mixer.get_init():
            voice_mixer.init(frequency=22050)
            
            
        tts = gTTS(text=text, lang='es')
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        voice_mixer.Sound(buf).play()
        
    except:
        pass 

def create_sector_polygon(center, r_in, r_out, a0, a1, segments=30):
    pts = []
    for i in range(segments + 1):
        a = a0 + (a1 - a0) * (i / segments)
        pts.append((center[0] + r_out * math.cos(a), center[1] + r_out * math.sin(a)))
    for i in range(segments, -1, -1):
        a = a0 + (a1 - a0) * (i / segments)
        pts.append((center[0] + r_in * math.cos(a), center[1] + r_in * math.sin(a)))
    return pts

def draw_slices(surface, center, r0, r1, labels, sel_idx, active, hi_col, lo_col, txt_color, font):
    n = len(labels)
    for i, lbl in enumerate(labels):
        start = 2 * math.pi * i / n
        end = 2 * math.pi * (i + 1) / n
        color = hi_col if active and i == sel_idx else lo_col
        poly = create_sector_polygon(center, r0, r1, start, end)
        pygame.draw.polygon(surface, color, poly)
        pygame.draw.polygon(surface, (0, 0, 0), poly, 2)
        mid = (start + end) / 2
        text_r = r0 + (r1 - r0) * 0.55
        x = center[0] + text_r * math.cos(mid)
        y = center[1] + text_r * math.sin(mid)
        txt = font.render(lbl, True, txt_color)
        rect = txt.get_rect(center=(x, y))
        surface.blit(txt, rect)

def main():
    pygame.init()
    pygame.mixer.init()

    text_prediction_enabled = True
    
    try:
        click_sound = pygame.mixer.Sound("click.wav")
    except:
        click_sound = None

    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    WIDTH, HEIGHT = screen.get_size()  
    pygame.display.set_caption("Teclado Circular y Tradicional")
    # pygame.key.set_repeat(300, 100) 

    typed_text = ""
    caps_active = False
    acentos_active = False
    zoom_factor = 1.0
    night_mode = False
    keyboard_order = 'qwerty'
    keyboard_style = 'circular'
    last_caps_toggle = 0
    last_acentos_toggle = 0
    navegacion_circular = ['predicciones', 'inner', 'outer', 'extra', 'config']
    navegacion_traditional = ['extra', 'letras_fila3', 'letras_fila2', 'letras_fila1', 'inner','predicciones', 'config']
    zona_actual_idx = 2  
    keyboard_style = 'circular'  
    indice_seleccion = {
        'circular': {
            'predicciones': 0,
            'inner': 0,
            'outer': 0,  
            'extra': 0,
            'config': 0
        },
        'traditional': {
            'extra': 0,
            'letras_fila3': 0,  
            'letras_fila2': 0,
            'letras_fila1': 0,
            'inner': 0,
            'predicciones': 0,
            'config': 0
        }
    }

    seleccion_actual = indice_seleccion[keyboard_style]

    i_radii = (150, 205)
    o_radii = (210, 285)
    e_radii = (290, 345)
    
    qwerty_order = list('qwertyuiopasdfghjklñzxcvbnm')
    
    spanish_alphabet = [
        'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 
        'k', 'l', 'm', 'n', 'ñ', 'o', 'p', 'q', 'r', 's', 
        't', 'u', 'v', 'w', 'x', 'y', 'z'
    ]
    alphabetical_order = [c for c in spanish_alphabet if c in qwerty_order]
    
    lower_letters = qwerty_order.copy()
    upper_letters = [c.upper() for c in lower_letters]
    
    # Definir acentos
    vocales_acento = {
        'a': 'á', 'e': 'é', 'i': 'í', 'o': 'ó', 'u': 'ú',
        'A': 'Á', 'E': 'É', 'I': 'Í', 'O': 'Ó', 'U': 'Ú'
    }
    
    # Teclas especiales
    numbers = [str(i) for i in range(10)] + ['?', '!']
    special_keys = ['aceptar', 'borrar', 'espacio', 'acentos', 'caps']
    
    formatted_special_keys = [key.capitalize() for key in special_keys]
    
    templates = {
        'inner': numbers.copy(),
        'outer': lower_letters.copy(),
        'extra': formatted_special_keys.copy(),
        'letras_fila1': list('qwertyuiop'),
        'letras_fila2': list('asdfghjkl'),
        'letras_fila3': list('zxcvbnmñ')
    }
    
    # Paleta de colores
    colors = {
        'inner': (140, 174, 222),
        'outer': (137, 221, 240),
        'extra': (161, 234, 214),
        'background': (240, 240, 240),
        'background_night': (66, 66, 66),
        'text': (0, 0, 0),
        'text_night': (255, 255, 255),
        'border': (150, 150, 150),
        'border_night': (100, 100, 100),
        'acento_active': (255, 120, 120),
        'acento_active_night': (200, 80, 80),
        'key_pressed': (200, 200, 255),
        'key_pressed_night': (100, 100, 150),
        'inner_night': (80, 104, 133),
        'outer_night': (70, 120, 140),
        'extra_night': (80, 140, 120)
    }
    
    center = (WIDTH // 2, HEIGHT // 2 + 100)
    font_base = 28

    # Botón de configuración
    config_btn = pygame.Rect(WIDTH - 90, 30, 70, 70)
    config_menu_active = False
    config_options = [
        {"name": "Aumentar zoom (+)", "action": "zoom_in"},
        {"name": "Disminuir zoom (-)", "action": "zoom_out"},
        {"name": "Modo claro" if night_mode else "Modo oscuro", "action": "toggle_night_mode"},
        {"name": f"Teclado: {'Alfabético' if keyboard_order == 'qwerty' else 'QWERTY'}", 
         "action": "toggle_keyboard_order"},
        {"name": f"Estilo: {'Tradicional' if keyboard_style == 'circular' else 'Circular'}", 
         "action": "toggle_keyboard_style"},
        {"name": f"Predicción: {'Desactivar' if text_prediction_enabled else 'Activar'}", 
         "action": "toggle_text_prediction"}
    ]
    config_option_rects = []

    clock = pygame.time.Clock()
    suggestion_boxes = []
    suggestions = []
    suggestion_type = ''
    running = True

    def get_zonas_activas():
        if keyboard_style == 'circular':
            return navegacion_circular
        else:
            return navegacion_traditional
    
    def get_keyboard_rows(order):
        letters = spanish_alphabet if order == 'alphabetic' else qwerty_order
        return [
            numbers,
            letters[:10],
            letters[10:19],
            letters[19:],
            formatted_special_keys
        ]

    def update_keyboard_order():
        nonlocal lower_letters, upper_letters, templates
        if keyboard_order == 'alphabetic':
            letters = spanish_alphabet.copy()
        else:
            letters = qwerty_order.copy()
        
        lower_letters = letters.copy()
        upper_letters = [c.upper() for c in lower_letters]
        
        templates['outer'] = upper_letters.copy() if caps_active else lower_letters.copy()
        
        templates['letras_fila1'] = lower_letters[:10]  
        templates['letras_fila2'] = lower_letters[10:19] 
        templates['letras_fila3'] = lower_letters[19:]   
        
        for option in config_options:
            if option["action"] == "toggle_keyboard_order":
                option["name"] = f"Teclado: {'Alfabético' if keyboard_order == 'qwerty' else 'QWERTY'}"

    def update_night_mode_text():
        for option in config_options:
            if option["action"] == "toggle_night_mode":
                option["name"] = "Modo claro" if night_mode else "Modo noche"

    def update_keyboard_style_text():
        for option in config_options:
            if option["action"] == "toggle_keyboard_style":
                option["name"] = f"Estilo: {'Tradicional' if keyboard_style == 'circular' else 'Circular'}"

    def toggle_keyboard_style():
        nonlocal keyboard_style, zona_actual_idx
        keyboard_style = 'traditional' if keyboard_style == 'circular' else 'circular'
        zona_actual_idx = 2  
        for zone in indice_seleccion[keyboard_style]:
            indice_seleccion[keyboard_style][zone] = 0
        indice_seleccion['circular']['predicciones'] = 0
        indice_seleccion['traditional']['predicciones'] = 0

    def handle_acentos_click():
        nonlocal acentos_active, last_acentos_toggle
        current_time = pygame.time.get_ticks()
        if current_time - last_acentos_toggle > 200:
            acentos_active = not acentos_active
            last_acentos_toggle = current_time
        return True
    
    def update_text_prediction_text():
        for option in config_options:
            if option["action"] == "toggle_text_prediction":
                option["name"] = f"Predicción: {'Desactivar' if text_prediction_enabled else 'Activar'}"

    def draw_traditional_keyboard():
        current_zones = get_zonas_activas()  
        current_zone = current_zones[zona_actual_idx]
        
        key_height = int(80 * zoom_factor)
        special_key_height = int(80 * zoom_factor)
        key_spacing = int(10 * zoom_factor)
        special_key_spacing = int(12 * zoom_factor)
        row_spacing = int(12 * zoom_factor)
        keyboard_height = int(480 * zoom_factor)
        keyboard_rect = pygame.Rect(20, HEIGHT - keyboard_height - 10, WIDTH - 40, keyboard_height)
        
        pygame.draw.rect(screen, colors['background_night'] if night_mode else colors['background'], 
                        keyboard_rect, border_radius=12)
        border_color = colors['border_night'] if night_mode else colors['border']
        pygame.draw.rect(screen, border_color, keyboard_rect, 2, border_radius=12)
        
        # Filas del teclado
        rows = [
            {'type': 'inner', 'keys': templates['inner']},
            {'type': 'letras_fila1', 'keys': templates['letras_fila1']},
            {'type': 'letras_fila2', 'keys': templates['letras_fila2']},
            {'type': 'letras_fila3', 'keys': templates['letras_fila3']},
            {'type': 'extra', 'keys': templates['extra']}
        ]
        
        start_y = HEIGHT - keyboard_height
        
        for i, row_data in enumerate(rows):
            row_type = row_data['type']
            keys = row_data['keys']
            
            if row_type == 'extra':
                key_widths = {
                    'Aceptar': 190, 'Borrar': 190, 'Espacio': 480, 
                    'Acentos': 190, 'Caps': 190
                }
                total_width = sum(key_widths[key] for key in keys) + (len(keys)-1)*special_key_spacing
                start_x = (WIDTH - total_width) // 2
                current_height = special_key_height
            else:
                key_width = 110 if i > 0 else 100
                total_width = len(keys) * key_width + (len(keys)-1)*key_spacing
                start_x = (WIDTH - total_width) // 2
                current_height = key_height
            
            for j, key in enumerate(keys):
                if row_type == 'extra':
                    width = key_widths[key]
                else:
                    width = key_width if i > 0 else 100  
                
                key_rect = pygame.Rect(
                    start_x, 
                    start_y + i * (current_height + row_spacing), 
                    width, 
                    current_height
                )
                
                is_selected = False
                if current_zone == row_type:
                    if row_type == 'extra':
                        is_selected = (indice_seleccion[keyboard_style][row_type] == j)
                    else:
                        is_selected = (indice_seleccion[keyboard_style][row_type] == j)
                
                hover = key_rect.collidepoint(mx, my)
                
                if row_type == 'inner':
                    color = colors['inner_night'] if night_mode else colors['inner']
                elif row_type.startswith('letras'):
                    color = colors['outer_night'] if night_mode else colors['outer']
                else:  # extra
                    color = colors['extra_night'] if night_mode else colors['extra']
                
                if key == 'Acentos' and acentos_active:
                    color = colors['acento_active_night'] if night_mode else colors['acento_active']
                
                if is_selected or hover:
                    color = colors['key_pressed_night'] if night_mode else colors['key_pressed']
                
                # Dibujar tecla
                pygame.draw.rect(screen, color, key_rect, border_radius=8)
                pygame.draw.rect(screen, border_color, key_rect, 1, border_radius=8)
                
                # Texto de la tecla
                display_char = key
                if row_type.startswith('letras'):
                    display_char = key.upper() if caps_active else key.lower()
                    if acentos_active and key.lower() in 'aeiou':
                        display_char = vocales_acento[display_char]
                
                key_text = small_font.render(display_char, True, colors['text_night'] if night_mode else colors['text'])
                text_rect = key_text.get_rect(center=key_rect.center)
                screen.blit(key_text, text_rect)
                
                start_x += width + (special_key_spacing if row_type == 'extra' else key_spacing)


    def navigate_traditional(key, navegacion_zonas, zona_idx, indice_seleccion,
                         templates, suggestions, config_menu_active, config_options):
        current_zones = get_zonas_activas()
        current_zone = current_zones[zona_idx]
        
        horizontal_zones = ['letras_fila1', 'letras_fila2', 'letras_fila3', 'inner', 'extra']
        
        if key == pygame.K_UP:
            if config_menu_active and current_zone == 'config':
                indice_seleccion[keyboard_style]['config'] = (indice_seleccion[keyboard_style]['config'] - 1) % len(config_options)
            else:
                prev_zone = current_zone
                prev_col = indice_seleccion[keyboard_style][current_zone]
                
                zona_idx = (zona_idx + 1) % len(navegacion_zonas)
                new_zone = current_zones[zona_idx]
                
                if prev_zone in horizontal_zones and new_zone in horizontal_zones:
                    max_col = len(templates[new_zone]) - 1
                    new_col = min(prev_col, max_col)
                    indice_seleccion[keyboard_style][new_zone] = new_col

        elif key == pygame.K_DOWN:
            if config_menu_active and current_zone == 'config':
                indice_seleccion[keyboard_style]['config'] = (indice_seleccion[keyboard_style]['config'] + 1) % len(config_options)
            else:
                prev_zone = current_zone
                prev_col = indice_seleccion[keyboard_style][current_zone]

                zona_idx = (zona_idx - 1) % len(navegacion_zonas)
                new_zone = current_zones[zona_idx]
                
                if prev_zone in horizontal_zones and new_zone in horizontal_zones:
                    max_col = len(templates[new_zone]) - 1
                    new_col = min(prev_col, max_col)
                    indice_seleccion[keyboard_style][new_zone] = new_col

        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            if config_menu_active and current_zone == 'config':
                if key == pygame.K_LEFT:
                    zona_idx = (zona_idx - 1) % len(navegacion_zonas)
                else:
                    zona_idx = (zona_idx + 1) % len(navegacion_zonas)
                config_menu_active = False
            elif current_zone == 'predicciones':
                max_i = len(suggestions)
                if max_i > 0:
                    step = -1 if key == pygame.K_LEFT else 1
                    indice_seleccion[keyboard_style]['predicciones'] = (indice_seleccion[keyboard_style]['predicciones'] + step) % max_i
                else:
                    indice_seleccion[keyboard_style]['predicciones'] = 0  
            elif current_zone in ['letras_fila1', 'letras_fila2', 'letras_fila3', 'inner', 'extra']:
                step = -1 if key == pygame.K_LEFT else 1
                new_col = indice_seleccion[keyboard_style][current_zone] + step
                max_col = len(templates[current_zone]) - 1
                indice_seleccion[keyboard_style][current_zone] = max(0, min(new_col, max_col))
            elif current_zone in templates:
                items = templates[current_zone]
                step = -1 if key == pygame.K_LEFT else 1
                indice_seleccion[keyboard_style][current_zone] = (indice_seleccion[keyboard_style][current_zone] + step) % len(items)
        
        return zona_idx, indice_seleccion, config_menu_active
    
    def select_traditional(zona, indice_seleccion_actual, templates, suggestions,
                       suggestion_type, typed_text, config_menu_active,
                       config_options, click_sound):
        nonlocal zoom_factor, night_mode, keyboard_order, text_prediction_enabled, caps_active, acentos_active, keyboard_style

        if zona == 'predicciones':
            if suggestions and 0 <= indice_seleccion[keyboard_style]['predicciones'] < len(suggestions):
                sug = suggestions[indice_seleccion[keyboard_style]['predicciones']]
                if suggestion_type == 'Autocompletado:':
                    parts = typed_text.strip().split()
                    if parts:
                        parts[-1] = sug
                        typed_text = ' '.join(parts) + ' '
                    else:
                        typed_text = sug + ' '
                else:
                    guardar_nueva_palabra(sug)
                    typed_text += sug + ' '

        elif zona == 'config':
            if not config_menu_active:
                config_menu_active = True
                indice_seleccion_actual['config'] = 0
            else:
                action = config_options[indice_seleccion_actual['config']]['action']
                if action == "zoom_in":
                    zoom_factor = min(2.0, zoom_factor + 0.1)
                elif action == "zoom_out":
                    zoom_factor = max(0.5, zoom_factor - 0.1)
                elif action == "toggle_night_mode":
                    night_mode = not night_mode
                    update_night_mode_text()
                elif action == "toggle_keyboard_order":
                    keyboard_order = 'alphabetic' if keyboard_order == 'qwerty' else 'qwerty'
                    update_keyboard_order()
                elif action == "toggle_keyboard_style":
                    keyboard_style = 'traditional' if keyboard_style == 'circular' else 'circular'
                    update_keyboard_style_text()
                elif action == "toggle_text_prediction":
                    text_prediction_enabled = not text_prediction_enabled
                    update_text_prediction_text()
                config_menu_active = False

        elif zona in ['extra', 'letras_fila3', 'letras_fila2', 'letras_fila1', 'inner']:
            if zona == 'inner':  
                sel = templates['inner'][indice_seleccion_actual['inner']]
                typed_text += sel

            elif zona.startswith('letras_fila'):  
                fila = zona.split('_')[-1]  
                letras = get_keyboard_rows(keyboard_order)[int(fila[-1])]  
                sel = letras[indice_seleccion_actual[zona]]
                
                if acentos_active and sel.lower() in 'aeiou':
                    typed_text += vocales_acento[sel.upper() if caps_active else sel.lower()]
                    acentos_active = False
                else:
                    typed_text += sel.upper() if caps_active else sel.lower()

            elif zona == 'extra':  
                sel = templates['extra'][indice_seleccion_actual['extra']]
                if sel.lower() == 'aceptar':
                    speak_spanish(typed_text)
                    typed_text = ''
                elif sel.lower() == 'borrar':
                    typed_text = typed_text[:-1]
                elif sel.lower() == 'espacio':
                    palabras = typed_text.strip().split()
                    if palabras:
                        guardar_nueva_palabra(palabras[-1])
                    typed_text += ' '
                elif sel.lower() == 'acentos':
                    handle_acentos_click()
                elif sel.lower() == 'caps':
                    caps_active = not caps_active

        if click_sound:
            click_sound.play()

        return typed_text, config_menu_active

    def handle_traditional_key_click(pos):
            nonlocal typed_text, acentos_active, caps_active, last_acentos_toggle, last_caps_toggle
            
            rows = get_keyboard_rows(keyboard_order)
            key_height = int(80 * zoom_factor)  
            special_key_height = int(80 * zoom_factor)
            key_spacing = int(10 * zoom_factor)
            special_key_spacing = int(12 * zoom_factor)
            row_spacing = int(12 * zoom_factor)
            keyboard_height = int(480 * zoom_factor)
            start_y = HEIGHT - keyboard_height
            
            for i, row in enumerate(rows):
                if i == len(rows) - 1:
                    key_widths = {
                        'Aceptar': 190,
                        'Borrar': 190,
                        'Espacio': 480,
                        'Acentos': 190,
                        'Caps': 190
                    }
                    total_width = sum(key_widths[key] for key in row) + (len(row) - 1) * special_key_spacing
                    start_x = (WIDTH - total_width) // 2
                    
                    for key in row:
                        width = key_widths[key]
                        key_rect = pygame.Rect(start_x, start_y + i * (special_key_height + row_spacing), 
                                            width, special_key_height)
                        
                        if key_rect.collidepoint(pos):
                            current_time = pygame.time.get_ticks()
                            if click_sound:
                                click_sound.play()
                                
                            if key == 'Acentos':
                                if current_time - last_acentos_toggle > 200:
                                    acentos_active = not acentos_active
                                    last_acentos_toggle = current_time
                                return True
                            elif key == 'Caps':
                                if current_time - last_caps_toggle > 200:
                                    caps_active = not caps_active
                                    last_caps_toggle = current_time
                                    templates['outer'] = upper_letters.copy() if caps_active else lower_letters.copy()
                            elif key == 'Borrar':
                                typed_text = typed_text[:-1]
                            elif key == 'Espacio':
                                palabras = typed_text.strip().split()
                                if palabras:
                                    guardar_nueva_palabra(palabras[-1])
                                typed_text += ' '
                            elif key == 'Aceptar':
                                speak_spanish(typed_text)
                                typed_text = ''
                            
                            return True
                        
                        start_x += width + special_key_spacing
                    continue
                
                key_width = 110 if i > 0 else 100
                spacing = key_spacing
                total_width = len(row) * key_width + (len(row) - 1) * spacing
                start_x = (WIDTH - total_width) // 2
                
                for key in row:
                    key_rect = pygame.Rect(start_x, start_y + i * (key_height + row_spacing), key_width, key_height)
                    
                    if key_rect.collidepoint(pos):
                        if click_sound:
                            click_sound.play()
                            
                        if key.isalpha():
                            if acentos_active and key.lower() in 'aeiou':
                                typed_text += vocales_acento[key.upper() if caps_active else key]
                                acentos_active = False
                            else:
                                typed_text += key.upper() if caps_active else key
                        else:
                            typed_text += key
                        
                        return True
                    
                    start_x += key_width + spacing
            return False

    def draw_slices(surface, center, r0, r1, labels, sel_idx, active, txt_color, font):
        n = len(labels)
        for i, lbl in enumerate(labels):
            start = -math.pi/2 + 2 * math.pi * i / n
            end = -math.pi/2 + 2 * math.pi * (i + 1) / n
            
            if r0 == i_radii[0] * zoom_factor:
                color = colors['inner_night'] if night_mode else colors['inner']
            elif r0 == o_radii[0] * zoom_factor:
                color = colors['outer_night'] if night_mode else colors['outer']
            else:
                color = colors['extra_night'] if night_mode else colors['extra']
            
            if active and i == sel_idx:
                color = colors['key_pressed_night'] if night_mode else colors['key_pressed']
            
            if lbl == 'Acentos' and acentos_active:
                color = colors['acento_active_night'] if night_mode else colors['acento_active']
            
            poly = create_sector_polygon(center, r0, r1, start, end)
            pygame.draw.polygon(surface, color, poly)
            border_color = colors['border_night'] if night_mode else colors['border']
            pygame.draw.polygon(surface, border_color, poly, 2)
            mid = (start + end) / 2
            text_r = r0 + (r1 - r0) * 0.55
            x = center[0] + text_r * math.cos(mid)
            y = center[1] + text_r * math.sin(mid)
            
            display_char = lbl
            if acentos_active and lbl in vocales_acento:
                display_char = vocales_acento[lbl]
            
            txt = font.render(display_char, True, txt_color)  
            rect = txt.get_rect(center=(x, y))
            surface.blit(txt, rect)

    update_keyboard_order()
    update_night_mode_text()
    update_keyboard_style_text()
    update_text_prediction_text()

    while running:
        navegacion_zonas = get_zonas_activas()
        zona_actual_idx %= len(navegacion_zonas)
        mx, my = pygame.mouse.get_pos()
        
        if night_mode:
            screen.fill(colors['background_night'])
            text_color = colors['text_night']
        else:
            screen.fill(colors['background'])
            text_color = colors['text']

        base_font_size = int(28 * zoom_factor)  
        font_main = pygame.font.SysFont('Arial', base_font_size)
        small_font = pygame.font.SysFont('Arial', base_font_size)  
        text_display_font =  pygame.font.SysFont('Arial', base_font_size*3)

        if text_prediction_enabled:
            if typed_text.strip():
                if typed_text.endswith(' '):
                    suggestion_type = 'Siguiente:'
                    suggestions = get_next_word_suggestions(typed_text)
                else:
                    suggestion_type = 'Autocompletado:'
                    last = typed_text.strip().split()[-1]
                    suggestions = get_autocomplete_suggestions(last)
            else:
                suggestion_type = 'Palabras iniciales:'
                suggestions = initial_words.copy()
        else:
            suggestion_type = ''
            suggestions = []

        font_height = text_display_font.get_height()
        max_line_width = WIDTH - 200
        x_pos = 100
        y_pos = 100
        
        words = typed_text.split(' ')
        current_line = []
        current_line_width = 0
        
        for word in words:
            word_surface = text_display_font.render(word + ' ', True, text_color)
            word_width = word_surface.get_width()
            
            if current_line_width + word_width <= max_line_width:
                current_line.append(word)
                current_line_width += word_width
            else:
                if word_width > max_line_width:
                    split_index = 0
                    while split_index < len(word):
                        remaining_space = max_line_width - current_line_width
                        if remaining_space <= 0:
                            line_text = ' '.join(current_line)
                            line_surface = text_display_font.render(line_text, True, text_color)
                            screen.blit(line_surface, (x_pos, y_pos))
                            y_pos += font_height
                            current_line = []
                            current_line_width = 0
                            remaining_space = max_line_width
                        
                        test_text = ''
                        char_count = 0
                        for char in word[split_index:]:
                            test_text += char
                            test_width = text_display_font.size(test_text)[0]
                            if test_width <= remaining_space:
                                char_count += 1
                            else:
                                break
                        
                        if char_count == 0:
                            char_count = 1
                        
                        current_line.append(word[split_index:split_index+char_count])
                        current_line_width += text_display_font.size(word[split_index:split_index+char_count] + ' ')[0]
                        split_index += char_count
                else:
                    line_text = ' '.join(current_line)
                    line_surface = text_display_font.render(line_text, True, text_color)
                    screen.blit(line_surface, (x_pos, y_pos))
                    y_pos += font_height
                    current_line = [word]
                    current_line_width = word_width
        
        if current_line:
            line_text = ' '.join(current_line)
            line_surface = text_display_font.render(line_text, True, text_color)
            screen.blit(line_surface, (x_pos, y_pos))

        suggestion_boxes.clear()
        if suggestion_type:
            st_surf = small_font.render(suggestion_type, True, (150, 150, 200) if night_mode else (50, 50, 50))
            
            if keyboard_style == 'circular':
                st_rect = st_surf.get_rect(center=(center[0], center[1] - 40)) 
                screen.blit(st_surf, st_rect)
                suggestions_width = sum(small_font.size(sug)[0] for sug in suggestions) + 20 * (len(suggestions) - 1)
                start_x = center[0] - suggestions_width // 2  
                
                for i, sug in enumerate(suggestions):
                    s_surf = small_font.render(sug, True, (255, 255, 255) if night_mode else (20, 20, 200))
                    s_rect = s_surf.get_rect(midleft=(start_x, center[1]))  
                    if i == indice_seleccion[keyboard_style]['predicciones'] and navegacion_zonas[zona_actual_idx] == 'predicciones':
                        highlight_color = colors['key_pressed_night'] if night_mode else colors['key_pressed']
                        pygame.draw.rect(screen, highlight_color, s_rect.inflate(20, 10), border_radius=6)
                    screen.blit(s_surf, s_rect)
                    suggestion_boxes.append((s_rect, sug))
                    start_x += small_font.size(sug)[0] + 20  
                    
            else:
                title_y = center[1] - int(260 * zoom_factor)
                suggestions_y = center[1] - int(220 * zoom_factor)
                st_rect = st_surf.get_rect(center=(center[0], title_y))
                screen.blit(st_surf, st_rect)
                suggestions_width = sum(small_font.size(sug)[0] for sug in suggestions) + 30 * (len(suggestions) - 1)
                start_x = center[0] - suggestions_width // 2
                
                for i, sug in enumerate(suggestions):
                    s_surf = small_font.render(sug, True, (255, 255, 255) if night_mode else (20, 20, 200))
                    s_rect = s_surf.get_rect(midleft=(start_x, suggestions_y))
                    # Dibujar el resaltado después de calcular s_rect
                    if (navegacion_zonas[zona_actual_idx] == 'predicciones' and 
                        indice_seleccion[keyboard_style]['predicciones'] == i):
                        highlight_color = colors['key_pressed_night'] if night_mode else colors['key_pressed']
                        pygame.draw.rect(screen, highlight_color, s_rect.inflate(20, 10), border_radius=6)
                    screen.blit(s_surf, s_rect)
                    suggestion_boxes.append((s_rect, sug))
                    start_x += small_font.size(sug)[0] + 30

        if keyboard_style == 'circular':
            r_inner = tuple(v * zoom_factor for v in i_radii)
            r_outer = tuple(v * zoom_factor for v in o_radii)
            r_extra = tuple(v * zoom_factor for v in e_radii)
            
            dx, dy = mx - center[0], my - center[1]
            dist = math.hypot(dx, dy)
            ang = math.atan2(dy, dx) % (2 * math.pi)
            sel_ring = None
            sel_idx = -1
            
            for ring, (r0, r1) in zip(['inner', 'outer', 'extra'], [r_inner, r_outer, r_extra]):
                if r0 <= dist <= r1:
                    sel_ring = ring
                    sel_idx = int(((ang + math.pi/2) % (2 * math.pi)) / (2 * math.pi) * len(templates[ring]))
                    break

            for i, (ring, (r0, r1)) in enumerate(zip(['inner', 'outer', 'extra'], [r_inner, r_outer, r_extra])):
                is_active = (navegacion_zonas[zona_actual_idx] == ring)
                sel_idx = indice_seleccion[keyboard_style][ring] if is_active else -1
                draw_slices(screen, center, r0, r1, templates[ring], sel_idx, is_active, text_color, font_main)

        else:
            draw_traditional_keyboard()

        highlight_color = colors['key_pressed_night'] if night_mode else colors['key_pressed']
        hover_or_selected = config_btn.collidepoint(mx, my) or (navegacion_zonas[zona_actual_idx] == 'config' and not config_menu_active)

        if config_menu_active or hover_or_selected:
            btn_color = highlight_color
        else:
            btn_color = (200, 200, 200)

        pygame.draw.rect(screen, btn_color, config_btn, border_radius=8)
        pygame.draw.rect(screen, colors['border_night'] if night_mode else colors['border'], config_btn, 2, border_radius=8)

        gear_font = pygame.font.SysFont('Segoe UI Symbol', max(20, int(font_base * zoom_factor)))
        gear_icon = gear_font.render('⚙', True, text_color)
        gear_rect = gear_icon.get_rect(center=config_btn.center)
        screen.blit(gear_icon, gear_rect)

        if config_menu_active:
            menu_width = int(300 * zoom_factor)  
            option_height = int(50 * zoom_factor)  
            menu_height = len(config_options) * option_height + 10
            menu_rect = pygame.Rect(WIDTH - menu_width - 20, 100, menu_width, menu_height)

            pygame.draw.rect(screen, (220, 220, 240) if not night_mode else (60, 60, 80), menu_rect, border_radius=12)
            pygame.draw.rect(screen, colors['border'], menu_rect, 2, border_radius=12)
            
            config_option_rects = []
            for i, option in enumerate(config_options):
                option_rect = pygame.Rect(
                    menu_rect.x + 10,
                    menu_rect.y + 10 + i * option_height,
                    menu_rect.width - 20,
                    option_height - 10
                )
                config_option_rects.append((option_rect, option["action"]))
                
                # Determinar color basado en selección por teclado o mouse
                is_selected = (navegacion_zonas[zona_actual_idx] == 'config' and 
                            indice_seleccion[keyboard_style]['config'] == i)
                is_hovered = option_rect.collidepoint(mx, my)
                
                if is_selected or is_hovered:
                    bg_color = (200, 200, 255) if not night_mode else (100, 100, 150)
                else:
                    bg_color = (180, 180, 200) if not night_mode else (80, 80, 100)
                
                pygame.draw.rect(screen, bg_color, option_rect, border_radius=8)
                pygame.draw.rect(screen, colors['border'], option_rect, 1, border_radius=8)
                
                option_text = small_font.render(option["name"], True, text_color)
                text_rect = option_text.get_rect(center=option_rect.center)
                screen.blit(option_text, text_rect)


        pygame.draw.circle(screen, (255, 0, 0), (mx, my), 8, 2)

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            
            elif e.type == pygame.KEYDOWN:
                navegacion_zonas = get_zonas_activas()
                current_zones = get_zonas_activas()
                current_zone = current_zones[zona_actual_idx]
                if keyboard_style == 'circular':
                    current_zones = get_zonas_activas()  
                    current_zone = current_zones[zona_actual_idx]

                    if e.key == pygame.K_UP:
                        if config_menu_active and current_zone == 'config':
                            indice_seleccion[keyboard_style]['config'] = (indice_seleccion[keyboard_style]['config'] - 1) % len(config_options)
                        else:
                            zona_actual_idx = (zona_actual_idx + 1) % len(navegacion_zonas)

                    elif e.key == pygame.K_DOWN:
                        if config_menu_active and current_zone == 'config':
                            indice_seleccion[keyboard_style]['config'] = (indice_seleccion[keyboard_style]['config'] + 1) % len(config_options)
                        else:
                            zona_actual_idx = (zona_actual_idx - 1) % len(navegacion_zonas)

                    elif (e.key == pygame.K_LEFT or e.key == pygame.K_RIGHT):
                        current_zones = get_zonas_activas()  
                        current_zone = current_zones[zona_actual_idx]
                        if config_menu_active and current_zone == 'config':
                            config_menu_active = False
                            if e.key == pygame.K_LEFT:
                                zona_actual_idx = (zona_actual_idx - 1) % len(navegacion_zonas)
                            else:  
                                zona_actual_idx = (zona_actual_idx + 1) % len(navegacion_zonas)
                            current_zone = current_zones[zona_actual_idx]  
                        
                        elif current_zone == 'config' and not config_menu_active:
                            if e.key == pygame.K_LEFT:
                                zona_actual_idx = (zona_actual_idx - 1) % len(navegacion_zonas)
                            else:  
                                zona_actual_idx = (zona_actual_idx + 1) % len(navegacion_zonas)
                            current_zone = current_zones[zona_actual_idx]
                        
                        elif current_zone == 'predicciones':
                            if e.key == pygame.K_LEFT:
                                if len(suggestions) > 0:
                                    indice_seleccion[keyboard_style]['predicciones'] = (indice_seleccion[keyboard_style]['predicciones'] - 1) % len(suggestions)
                                else:
                                    indice_seleccion[keyboard_style]['predicciones'] = 0
                            else:
                                if len(suggestions) > 0:
                                    indice_seleccion[keyboard_style]['predicciones'] = (indice_seleccion[keyboard_style]['predicciones'] + 1) % len(suggestions)
                                else:
                                    indice_seleccion[keyboard_style]['predicciones'] = 0
                        
                        else:  
                            items = templates[current_zone]
                            step = -1 if e.key == pygame.K_LEFT else 1
                            indice_seleccion[keyboard_style][current_zone] = (
                                indice_seleccion[keyboard_style][current_zone] + step
                            ) % len(items)

                    elif e.key == pygame.K_RETURN:
                        if keyboard_style == 'traditional':
                            typed_text, config_menu_active = select_traditional(
                                navegacion_zonas[zona_actual_idx],
                                indice_seleccion[keyboard_style],
                                templates,
                                suggestions,
                                suggestion_type,
                                typed_text,
                                config_menu_active,
                                config_options,
                                click_sound
                            )
                        else:
                            if current_zone == 'predicciones':
                                if suggestions and 0 <= indice_seleccion[keyboard_style]['predicciones'] < len(suggestions):
                                    sug = suggestions[indice_seleccion[keyboard_style]['predicciones']]
                                    if suggestion_type == 'Autocompletado:':
                                        parts = typed_text.strip().split()
                                        if parts:
                                            parts[-1] = sug
                                            typed_text = ' '.join(parts) + ' '
                                        else:
                                            typed_text = sug + ' '
                                    else:
                                        guardar_nueva_palabra(sug)
                                        typed_text += sug + ' '
                            elif current_zone == 'config':
                                if not config_menu_active:
                                    config_menu_active = True
                                    indice_seleccion['config'] = 0
                                else:

                                    if 0 <= indice_seleccion[keyboard_style]['config'] < len(config_options):
                                        action = config_options[indice_seleccion[keyboard_style]['config']]['action']
                                        if action == "zoom_in":
                                            zoom_factor = min(2.0, zoom_factor + 0.1)
                                        elif action == "zoom_out":
                                            zoom_factor = max(0.5, zoom_factor - 0.1)
                                        elif action == "toggle_night_mode":
                                            night_mode = not night_mode
                                            update_night_mode_text()
                                        elif action == "toggle_keyboard_order":
                                            keyboard_order = 'alphabetic' if keyboard_order == 'qwerty' else 'qwerty'
                                            update_keyboard_order()
                                        elif action == "toggle_keyboard_style":
                                            keyboard_style = 'traditional' if keyboard_style == 'circular' else 'circular'
                                            update_keyboard_style_text()
                                        elif action == "toggle_text_prediction":
                                            text_prediction_enabled = not text_prediction_enabled
                                            update_text_prediction_text()
                                    
                                    config_menu_active = False
                                if click_sound:
                                    click_sound.play()
                            else:

                                if current_zone in templates and 0 <= indice_seleccion[keyboard_style][current_zone] < len(templates[current_zone]):
                                    selected_item = templates[current_zone][indice_seleccion[keyboard_style][current_zone]]
                                    
                                    if current_zone == 'outer' and selected_item.isalpha():
                                        if acentos_active and selected_item.lower() in 'aeiou':
                                            typed_text += vocales_acento[selected_item.upper() if caps_active else selected_item]
                                            acentos_active = False
                                        else:
                                            typed_text += selected_item.upper() if caps_active else selected_item
                                    elif current_zone == 'inner':
                                        typed_text += selected_item
                                    elif current_zone == 'extra':
                                        if selected_item.lower() == 'aceptar':
                                            speak_spanish(typed_text)
                                            typed_text = ''
                                        elif selected_item.lower() == 'borrar':
                                            typed_text = typed_text[:-1]
                                        elif selected_item.lower() == 'espacio':
                                            palabras = typed_text.strip().split()
                                            if palabras:
                                                guardar_nueva_palabra(palabras[-1])
                                            typed_text += ' '
                                        elif selected_item.lower() == 'acentos':
                                            handle_acentos_click()
                                        elif selected_item.lower() == 'caps':
                                            current_time = pygame.time.get_ticks()
                                            if current_time - last_caps_toggle > 200:
                                                caps_active = not caps_active
                                                last_caps_toggle = current_time
                                                templates['outer'] = upper_letters.copy() if caps_active else lower_letters.copy()

                            if click_sound:
                                click_sound.play()

                    elif e.key == pygame.K_ESCAPE:
                        if config_menu_active:
                            config_menu_active = False
                        else:
                            running = False
                elif keyboard_style == 'traditional':
                    zona_actual_idx, indice_seleccion, config_menu_active = navigate_traditional(
                        e.key, navegacion_zonas, zona_actual_idx, indice_seleccion,
                        templates, suggestions, config_menu_active, config_options
                    )
                    if e.key == pygame.K_RETURN:
                        typed_text, config_menu_active = select_traditional(
                            navegacion_zonas[zona_actual_idx],
                            indice_seleccion[keyboard_style],
                            templates,
                            suggestions,
                            suggestion_type,
                            typed_text,
                            config_menu_active,
                            config_options,
                            click_sound
                        )
                        

            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if config_btn.collidepoint(e.pos):
                    config_menu_active = not config_menu_active
                    if click_sound:
                        click_sound.play()
                    continue
                    
                if config_menu_active:
                    option_selected = False
                    for rect, action in config_option_rects:
                        if rect.collidepoint(e.pos):
                            if action == "zoom_in":
                                zoom_factor = min(2.0, zoom_factor + 0.1)
                            elif action == "zoom_out":
                                zoom_factor = max(0.5, zoom_factor - 0.1)
                            elif action == "toggle_night_mode":
                                night_mode = not night_mode
                                update_night_mode_text()
                            elif action == "toggle_keyboard_order":
                                keyboard_order = 'alphabetic' if keyboard_order == 'qwerty' else 'qwerty'
                                update_keyboard_order()
                            elif action == "toggle_keyboard_style":
                                keyboard_style = 'traditional' if keyboard_style == 'circular' else 'circular'
                                update_keyboard_style_text()
                            elif action == "toggle_text_prediction":
                                text_prediction_enabled = not text_prediction_enabled
                                update_text_prediction_text()
                            
                            option_selected = True
                            config_menu_active = False  
                            break
                    
                    if not option_selected and not menu_rect.collidepoint(e.pos):
                        config_menu_active = False
                    continue
                    
                    if not option_selected:
                        config_menu_active = False
                    continue
                    
                clicked = False
                for rect, sug in suggestion_boxes:
                    if rect.collidepoint(e.pos):
                        if suggestion_type == 'Autocompletado:':
                            parts = typed_text.strip().split()
                            if parts:
                                parts[-1] = sug
                                typed_text = ' '.join(parts) + ' '
                            else:
                                typed_text = sug + ' '
                        else:
                            guardar_nueva_palabra(sug)
                            typed_text += sug + ' '
                        clicked = True
                        break
                        
                if clicked:
                    if click_sound:
                        click_sound.play()
                    continue
                    
                if keyboard_style == 'traditional':
                    if handle_traditional_key_click(e.pos):
                        continue
                
                if keyboard_style == 'circular' and sel_ring:
                    item = templates[sel_ring][sel_idx]
                    
                    if sel_ring == 'outer' and item.isalpha():
                        if acentos_active and item.lower() in 'aeiou':
                            typed_text += vocales_acento[item.upper() if caps_active else item]
                            acentos_active = False
                        else:
                            typed_text += item.upper() if caps_active else item
                            
                    elif sel_ring == 'inner':
                        typed_text += item
                        
                    else:
                        if item.lower() == 'aceptar':
                            speak_spanish(typed_text)
                            typed_text = ''
                        elif item.lower() == 'borrar':
                            typed_text = typed_text[:-1]
                        elif item.lower() == 'espacio':
                            palabras = typed_text.strip().split()
                            if palabras:
                                guardar_nueva_palabra(palabras[-1])
                            typed_text += ' '
                        elif item.lower() == 'acentos':
                            handle_acentos_click()
                        elif item.lower() == 'caps':
                            current_time = pygame.time.get_ticks()
                            if current_time - last_caps_toggle > 200:
                                caps_active = not caps_active
                                last_caps_toggle = current_time
                                templates['outer'] = upper_letters.copy() if caps_active else lower_letters.copy()
                            
                    if click_sound:
                        click_sound.play()

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

if __name__ == '__main__':
    main()