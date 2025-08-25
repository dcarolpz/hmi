import pygame
import math
import re
import os
import pyttsx3
from transformers import AutoTokenizer, GPT2LMHeadModel
import torch
from gtts import gTTS
import io

# ======== TEXT PREDICTOR SETUP ========
model_name = "flax-community/gpt-2-spanish"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = GPT2LMHeadModel.from_pretrained(model_name)
model.eval()

palabras_file = "palabras_comunicacion_esencial.txt"
if not os.path.exists(palabras_file):
    open(palabras_file, "w", encoding="utf-8").close()
with open(palabras_file, "r", encoding="utf-8") as f:
    spanish_words = [w.strip().lower() for w in f if w.strip()]

def is_valid_word(word):
    return bool(re.match(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑüÜ]+$', word))

def get_autocomplete_suggestions(prefix, max_suggestions=3):
    prefix = prefix.lower()
    return [w for w in spanish_words if w.startswith(prefix)][:max_suggestions]

def get_next_word_suggestions(text, max_suggestions=3):
    inputs = tokenizer(text, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
    logits = outputs.logits[0, -1, :]
    topk = torch.topk(logits, k=50)
    suggestions = []
    for idx in topk.indices:
        token = tokenizer.decode([idx.item()])
        if token.startswith(" "):
            w = token.strip()
            if is_valid_word(w) and w not in suggestions:
                suggestions.append(w)
        if len(suggestions) >= max_suggestions:
            break
    return suggestions

def guardar_nueva_palabra(word):
    global spanish_words
    w = word.lower()
    if is_valid_word(w) and w not in spanish_words:
        spanish_words.append(w)
        with open(palabras_file, "a", encoding="utf-8") as fout:
            fout.write(w + "\n")

# ======== PYGAME KEYBOARD SETUP ========
typed_text = ""
caps_active = False   # persistent Caps Lock
shift_active = False  # one-time Shift
zoom_factor = 1.0

def speak_spanish(text):
    tts = gTTS(text=text, lang='es')
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    pygame.mixer.init()
    pygame.mixer.music.load(buf, 'mp3')
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        pygame.time.wait(100)

# --- Auto‑Aim helper ---
def apply_autoaim(x_raw, y_raw, centers, k=1000.0, alpha=0.2, threshold=90):
    """
    x_raw, y_raw: raw cursor
    centers: dict of lists of (cx,cy)
    k: base force, alpha: blend factor, threshold: activation radius
    """
    min_dist = float('inf')
    best = (x_raw, y_raw)
    for ring_centers in centers.values():
        for (cx, cy) in ring_centers:
            dx, dy = x_raw - cx, y_raw - cy
            d = math.hypot(dx, dy)
            if d < min_dist:
                min_dist, best = d, (cx, cy)
    if min_dist > threshold:
        return x_raw, y_raw
    cx, cy = best
    dx, dy = cx - x_raw, cy - y_raw
    dist = math.hypot(dx, dy) + 1e-3
    force = k / dist
    x_corr = x_raw + (dx / dist) * force * alpha
    y_corr = y_raw + (dy / dist) * force * alpha
    return x_corr, y_corr

# Helper to draw slices
def create_sector_polygon(center, r_in, r_out, a0, a1, segments=30):
    pts = []
    for i in range(segments + 1):
        a = a0 + (a1 - a0) * (i / segments)
        pts.append((center[0] + r_out * math.cos(a), center[1] + r_out * math.sin(a)))
    for i in range(segments, -1, -1):
        a = a0 + (a1 - a0) * (i / segments)
        pts.append((center[0] + r_in * math.cos(a), center[1] + r_in * math.sin(a)))
    return pts

def draw_slices(surface, center, r0, r1, labels, sel_idx,
                active, hi_col, lo_col, txt_color, font):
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

# Main application loop
def main():
    global typed_text, caps_active, shift_active, zoom_factor
    pygame.init()
    pygame.mixer.init()
    try:
        click_sound = pygame.mixer.Sound("click.wav")
    except:
        click_sound = None

    WIDTH, HEIGHT = 900, 600
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Teclado Circular con Voice y Shift/Caps + AutoAim")
    pygame.key.set_repeat(200, 50)

    # Radii
    i_radii = (90, 140)
    o_radii = (150, 200)
    e_radii = (210, 260)
    # Base letter lists
    lower_letters = list('qwertyuiopasdfghjklñzxcvbnm')
    upper_letters = [c.upper() for c in lower_letters]
    templates = {
        'inner': [str(i) for i in range(10)] + ['?', '!'],
        'outer': lower_letters.copy(),
        'extra': ['Aceptar', 'Borrar', 'Espacio', 'Enter', 'Shift', 'Caps']
    }
    colors = {
        'inner': ((210, 210, 255), (255, 230, 140)),
        'outer': ((200, 255, 255), (230, 255, 180)),
        'extra': ((255, 230, 230), (255, 204, 204))
    }
    center = (WIDTH // 2, HEIGHT // 2 + 20)
    font_base = 28

    # --- Precompute centers for Auto‑Aim ---
    centers = {}
    for ring in ['inner','outer','extra']:
        labs = templates[ring]
        n = len(labs)
        if ring == 'inner': r0, r1 = i_radii
        if ring == 'outer': r0, r1 = o_radii
        if ring == 'extra': r0, r1 = e_radii
        mid_r = (r0 + r1) / 2
        lst = []
        for i in range(n):
            a0 = 2*math.pi * i / n
            a1 = 2*math.pi * (i+1) / n
            a = (a0 + a1) / 2
            lst.append((center[0] + mid_r*math.cos(a),
                        center[1] + mid_r*math.sin(a)))
        centers[ring] = lst

    # Zoom buttons
    plus_btn = pygame.Rect(WIDTH - 140, 20, 60, 50)
    minus_btn = pygame.Rect(WIDTH - 140, 80, 60, 50)

    clock = pygame.time.Clock()
    suggestion_boxes = []
    suggestions = []
    suggestion_type = ''
    running = True

    while running:
        screen.fill((245, 245, 245))
        
        # Update templates for outer ring based on caps/shift
        if caps_active or shift_active:
            templates['outer'] = upper_letters.copy()
        else:
            templates['outer'] = lower_letters.copy()

        # Fonts & scaled radii
        font_main = pygame.font.SysFont('Arial', max(20, int(font_base * zoom_factor)))
        small_font = pygame.font.SysFont('Arial', max(16, int(18 * zoom_factor)))
        r_inner = tuple(v * zoom_factor for v in i_radii)
        r_outer = tuple(v * zoom_factor for v in o_radii)
        r_extra = tuple(v * zoom_factor for v in e_radii)

        # Mouse raw + Auto‑Aim
        x_raw, y_raw = pygame.mouse.get_pos()
        mx, my = apply_autoaim(x_raw, y_raw, centers)

        dx, dy = mx - center[0], my - center[1]
        dist = math.hypot(dx, dy)
        ang = math.atan2(dy, dx) % (2 * math.pi)
        sel_ring = None
        sel_idx = -1
        for ring, (r0, r1) in zip(['inner', 'outer', 'extra'], [r_inner, r_outer, r_extra]):
            if r0 <= dist <= r1:
                sel_ring = ring
                sel_idx = int((ang / (2 * math.pi)) * len(templates[ring]))
                break

        # Build suggestions every frame
        if typed_text.strip():
            if typed_text.endswith(' '):
                suggestion_type = 'Siguiente:'
                suggestions = get_next_word_suggestions(typed_text)
            else:
                suggestion_type = 'Autocompletado:'
                last = typed_text.strip().split()[-1]
                suggestions = get_autocomplete_suggestions(last)
        else:
            suggestion_type = ''
            suggestions = []

        # Display typed text at top
        lines = []
        line = ''
        for w in typed_text.split(' '):
            test = line + w + ' '
            if small_font.size(test)[0] < WIDTH - 200:
                line = test
            else:
                lines.append(line)
                line = w + ' '
        lines.append(line)
        y0 = 20
        for ln in lines:
            surf = font_main.render(ln, True, (0, 0, 0))
            screen.blit(surf, (100, y0))
            y0 += font_main.get_height() + 5

        # Draw suggestions in circle center
        suggestion_boxes.clear()
        if suggestion_type:
            st_surf = small_font.render(suggestion_type, True, (50, 50, 50))
            st_rect = st_surf.get_rect(center=(center[0], center[1] - 40))
            screen.blit(st_surf, st_rect)
            for i, sug in enumerate(suggestions):
                offset = (i - (len(suggestions) - 1) / 2) * (small_font.size(sug)[0] + 20)
                s_surf = small_font.render(sug, True, (20, 20, 200))
                s_rect = s_surf.get_rect(center=(center[0] + offset, center[1]))
                screen.blit(s_surf, s_rect)
                suggestion_boxes.append((s_rect, sug))


        # 2) Ahora dibuja el teclado
        for ring, (r0, r1) in zip(['inner','outer','extra'], [r_inner, r_outer, r_extra]):
            lo_col, hi_col = colors[ring]
            idx = sel_idx if ring == sel_ring else -1
            draw_slices(screen, center, r0, r1, templates[ring], idx,
                        ring==sel_ring, hi_col, lo_col, (0,0,0), font_main)

        # 1) Dibuja los “centers” para depuración
        for ring_centers in centers.values():
            for cx, cy in ring_centers:
                pygame.draw.circle(screen, (0, 255, 0), (int(cx), int(cy)), 4) 


        # Draw zoom buttons
        pygame.draw.rect(screen, (200, 200, 200), plus_btn, border_radius=8)
        pygame.draw.rect(screen, (200, 200, 200), minus_btn, border_radius=8)
        screen.blit(font_main.render('+', True, (0, 0, 0)), plus_btn.inflate(-20, -20))
        screen.blit(font_main.render('-', True, (0, 0, 0)), minus_btn.inflate(-20, -20))

        # Draw cursor
        pygame.draw.circle(screen, (255, 0, 0), (int(mx), int(my)), 8, 2)

        # Event handling
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                # Zoom controls
                if plus_btn.collidepoint(e.pos):
                    zoom_factor += 0.1
                    continue
                if minus_btn.collidepoint(e.pos):
                    zoom_factor = max(0.5, zoom_factor - 0.1)
                    continue
                # Suggestion click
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
                            typed_text += sug + ' '
                        guardar_nueva_palabra(sug)
                        clicked = True
                        break
                if clicked:
                    if click_sound:
                        click_sound.play()
                    continue
                # Keyboard click handling
                if sel_ring:
                    item = templates[sel_ring][sel_idx]
                    if sel_ring == 'outer' and item.isalpha():
                        char = item
                        typed_text += char
                        if shift_active:
                            shift_active = False
                        guardar_nueva_palabra(char)
                    elif sel_ring == 'inner':
                        typed_text += item
                    else:
                        if item == 'Aceptar':
                            speak_spanish(typed_text)
                            typed_text = ''
                        elif item == 'Borrar':
                            typed_text = typed_text[:-1]
                        elif item == 'Espacio':
                            last = typed_text.strip().split()
                            if last:
                                guardar_nueva_palabra(last[-1])
                            typed_text += ' '
                        elif item == 'Enter':
                            last = typed_text.strip().split()
                            if last:
                                guardar_nueva_palabra(last[-1])
                            typed_text += '\n'
                        elif item == 'Shift':
                            shift_active = True
                        elif item == 'Caps':
                            caps_active = not caps_active
                    if click_sound:
                        click_sound.play()

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

if __name__ == '__main__':
    main()
    