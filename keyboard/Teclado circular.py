import pygame
import math
import threading
import tkinter as tk
import sys

# Texto que se irá escribiendo
typed_text = ""
# Estado de las letras: True = mayúsculas, False = minúsculas
letters_uppercase = True

# Diccionario de ejemplo para predicciones
dictionary = ["hola", "cómo", "estás", "bien", "gracias", "teclado", "predicción", "proyecto", "python", "ejemplo"]

def predict_words(current_text, dictionary, max_predictions=3):
    words = current_text.split()
    if not words:
        return []
    prefix = words[-1].lower()
    predictions = [word for word in dictionary if word.startswith(prefix)]
    return predictions[:max_predictions]

def run_tkinter():
    """
    Ventana de Tkinter que muestra el texto y las predicciones.
    """
    global typed_text
    root = tk.Tk()
    root.title("Texto Escrito y Predicciones")
    
    text_var = tk.StringVar()
    label = tk.Label(root, textvariable=text_var, font=("Helvetica", 20), padx=10, pady=10)
    label.pack()

    # Label para predicciones
    pred_var = tk.StringVar()
    pred_label = tk.Label(root, textvariable=pred_var, font=("Helvetica", 16), fg="blue", padx=10, pady=5)
    pred_label.pack()
    
    def update_text():
        text_var.set(typed_text)
        predictions = predict_words(typed_text, dictionary)
        pred_var.set("Predicciones: " + " | ".join(predictions))
        root.after(100, update_text)
    
    update_text()
    root.mainloop()

def create_sector_polygon(center, radius_inner, radius_outer, start_angle, end_angle, segments=30):
    """
    Crea una lista de puntos (x, y) que definen un sector (rebanada) de una dona,
    desde start_angle hasta end_angle, entre los radios radius_inner y radius_outer.
    'segments' controla la suavidad del arco.
    """
    points = []
    # Arco externo
    for i in range(segments + 1):
        angle = start_angle + (end_angle - start_angle) * (i / segments)
        x = center[0] + radius_outer * math.cos(angle)
        y = center[1] + radius_outer * math.sin(angle)
        points.append((x, y))
    # Arco interno (al revés)
    for i in range(segments, -1, -1):
        angle = start_angle + (end_angle - start_angle) * (i / segments)
        x = center[0] + radius_inner * math.cos(angle)
        y = center[1] + radius_inner * math.sin(angle)
        points.append((x, y))
    return points

def draw_donut_slices(
    screen, center, radius_inner, radius_outer, slices, 
    selected_index, is_active_ring, highlight_color, normal_color, text_color, font
):
    """
    Dibuja un 'anillo' subdividido en sectores (rebanadas). 
    - 'slices': lista de strings que se mostrarán en cada rebanada.
    - 'selected_index': índice de la rebanada seleccionada actualmente.
    - 'is_active_ring': si este anillo está activo (para resaltar la rebanada seleccionada).
    - 'highlight_color': color de la rebanada seleccionada.
    - 'normal_color': color de las rebanadas no seleccionadas.
    - 'text_color': color del texto.
    """
    n = len(slices)
    for i, slice_text in enumerate(slices):
        # Ángulos de inicio y fin para este sector
        start_angle = 2 * math.pi * i / n
        end_angle = 2 * math.pi * (i + 1) / n
        
        # Determinar color de fondo del sector
        if is_active_ring and i == selected_index:
            sector_color = highlight_color
        else:
            sector_color = normal_color
        
        # Crear el polígono del sector
        polygon_points = create_sector_polygon(center, radius_inner, radius_outer, start_angle, end_angle)
        # Dibujar el sector
        pygame.draw.polygon(screen, sector_color, polygon_points)
        # Dibujar el contorno en negro
        pygame.draw.polygon(screen, (0, 0, 0), polygon_points, 2)
        
        # Calcular la posición del texto (en el centro radial del sector)
        mid_angle = (start_angle + end_angle) / 2
        text_radius = (radius_inner + radius_outer) / 2  # Punto intermedio del anillo
        text_x = center[0] + text_radius * math.cos(mid_angle)
        text_y = center[1] + text_radius * math.sin(mid_angle)
        
        # Renderizar el texto
        rendered = font.render(slice_text, True, text_color)
        text_rect = rendered.get_rect(center=(text_x, text_y))
        screen.blit(rendered, text_rect)

def toggle_letters_case(letters):
    """
    Dado una lista de letras, invierte su mayúscula/minúscula.
    """
    return [char.lower() if char.isupper() else char.upper() for char in letters]

def main():
    global typed_text, letters_uppercase

    pygame.init()
    pygame.mixer.init()
    
    try:
        click_sound = pygame.mixer.Sound("click.wav")
    except Exception as e:
        print("No se pudo cargar click.wav:", e)
        click_sound = None

    WIDTH, HEIGHT = 1000, 600
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Teclado Circular en Rebanadas")
    
    pygame.key.set_repeat(200, 50)
    
    font = pygame.font.SysFont(None, 32)
    center = (WIDTH // 2, HEIGHT // 2)
    
    # Anillos (como en el código anterior)
    inner_slices = ["0","1","2","3","4","5","6","7","8","9","?","!"]
    inner_radius_inner, inner_radius_outer = 80, 130
    
    outer_slices = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    outer_radius_inner, outer_radius_outer = 140, 190
    
    extra_slices = ["Aceptar", "Borrar", "Espacio", "Enter", "Shift", "Caps"]
    extra_radius_inner, extra_radius_outer = 200, 250
    
    inner_index, outer_index, extra_index = 0, 0, 0
    selected_ring = "outer"
    
    # Inicia el hilo de Tkinter para mostrar el texto y las predicciones
    tk_thread = threading.Thread(target=run_tkinter, daemon=True)
    tk_thread.start()
    
    clock = pygame.time.Clock()
    running = True

    while running:
        screen.fill((255, 255, 255))
    
        
        # Dibujar cada anillo (interno, medio, externo)
        draw_donut_slices(
            screen, center, inner_radius_inner, inner_radius_outer, inner_slices,
            selected_index=inner_index,
            is_active_ring=(selected_ring == "inner"),
            highlight_color=(255, 200, 0),
            normal_color=(200, 200, 255),
            text_color=(0, 0, 0),
            font=font
        )
        draw_donut_slices(
            screen, center, outer_radius_inner, outer_radius_outer, outer_slices,
            selected_index=outer_index,
            is_active_ring=(selected_ring == "outer"),
            highlight_color=(255, 255, 150),
            normal_color=(200, 255, 200),
            text_color=(0, 0, 0),
            font=font
        )
        draw_donut_slices(
            screen, center, extra_radius_inner, extra_radius_outer, extra_slices,
            selected_index=extra_index,
            is_active_ring=(selected_ring == "extra"),
            highlight_color=(255, 150, 150),
            normal_color=(255, 200, 200),
            text_color=(0, 0, 0),
            font=font
        )
        
        # Manejo de eventos
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_LEFT:
                    if selected_ring == "inner":
                        inner_index = (inner_index - 1) % len(inner_slices)
                    elif selected_ring == "outer":
                        outer_index = (outer_index - 1) % len(outer_slices)
                    elif selected_ring == "extra":
                        extra_index = (extra_index - 1) % len(extra_slices)
                elif event.key == pygame.K_RIGHT:
                    if selected_ring == "inner":
                        inner_index = (inner_index + 1) % len(inner_slices)
                    elif selected_ring == "outer":
                        outer_index = (outer_index + 1) % len(outer_slices)
                    elif selected_ring == "extra":
                        extra_index = (extra_index + 1) % len(extra_slices)
                elif event.key == pygame.K_UP:
                    if selected_ring == "inner":
                        selected_ring = "outer"
                    elif selected_ring == "outer":
                        selected_ring = "extra"
                    else:
                        selected_ring = "inner"
                elif event.key == pygame.K_DOWN:
                    if selected_ring == "extra":
                        selected_ring = "outer"
                    elif selected_ring == "outer":
                        selected_ring = "inner"
                    else:
                        selected_ring = "extra"
                elif event.key == pygame.K_RETURN:
                    if selected_ring == "inner":
                        typed_text += inner_slices[inner_index]
                    elif selected_ring == "outer":
                        typed_text += outer_slices[outer_index]
                    elif selected_ring == "extra":
                        action = extra_slices[extra_index]
                        if action == "Aceptar":
                            print("Texto final:", typed_text)
                            typed_text = ""
                        elif action == "Borrar":
                            typed_text = typed_text[:-1]
                        elif action == "Espacio":
                            typed_text += " "
                        elif action == "Enter":
                            typed_text += "\n"
                        elif action in ["Shift", "Caps"]:
                            letters_uppercase = not letters_uppercase
                            if letters_uppercase:
                                outer_slices = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                            else:
                                outer_slices = list("abcdefghijklmnopqrstuvwxyz")
                    if click_sound:
                        click_sound.play()
        
        pygame.display.flip()
        clock.tick(30)
    
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()