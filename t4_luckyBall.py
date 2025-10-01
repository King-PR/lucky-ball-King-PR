'''
[CC3501] Modelación y Computación Gráfica para Ingenieros: Tarea 4 - Lucky Ball
Nombre: Pablo Reyes Pomés
Sección: 2
Fecha Entrega: 30-06-25
Profesor: Valentín Muñoz Apablaza
Auxiliares: Julieta Coloma, Catalina Gajardo

Este programa implementa una versión simplificada de un juego estilo Plinko 3D, donde el jugador controla
una esfera que cae y rebota sobre una serie de obstáculos dentro de una caja vertical cerrada.

Incluye:
- Física de colisión con rebotes realistas, restitución variable y deflexión angular.
- Tablero tridimensional cerrado con textura de fondo y paredes con textura de madera.
- Obstáculos 3D distribuidos en una cuadrícula, alternando modelos de rocas y árboles.
- Iluminación direccional y materiales definidos por componente (difusa, especular, ambiental).
- Sistema de puntaje basado en colisiones únicas con obstáculos.
- Mecanismo de softlock detection para reinicio automático en caso de atasco.
- Interfaz en pantalla que muestra el puntaje, récord y mensajes de reinicio contextual.

Controles:
- Flechas izquierda y derecha: movimiento horizontal de la esfera.
- Barra de espacio: soltar la esfera y reinicio de partida.
'''


# --- Imports y Configuración Inicial ---
from pyglet.graphics.shader import Shader, ShaderProgram
from pyglet.window import Window, key
from pyglet.gl import *
from pyglet.app import run
from pyglet import math
from pyglet import clock
from OpenGL.GL import GL_REPEAT
from pyglet.text import Label
import sys, os
import numpy as np

# Agrega la ruta de directorios superiores al sys.path para importar módulos locales
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# Importa módulos auxiliares y clases personalizadas
from utils.helpers import init_axis, mesh_from_file, init_pipeline
from utils.camera import FreeCamera
from utils.scene_graph import SceneGraph
from utils import shapes
from utils import colliders
from utils.drawables import (
    Texture,
    Model,
    SpotLight,
    PointLight,
    DirectionalLight,
    Material,
)


# --- Configuración de la Ventana Principal ---
class Controller(Window):
    """
    Clase principal que gestiona la ventana del juego y el estado de la lógica del juego.
    Hereda de pyglet.window.Window para manejar eventos de ventana.
    """
    def __init__(self, *args, **kwargs) -> None:
        """
        Inicializa la ventana y las propiedades del juego.
        """
        super().__init__(*args, **kwargs)
        self.time = 0.0                     # Tiempo transcurrido en el juego
        self.velocity = 0.0                 # Velocidad vertical actual de la esfera
        self.jump = False                   # Indica si la esfera está en el aire (para soltar la esfera)
        self.x_pos = 0.0                    # Posición horizontal actual de la esfera
        self.direction = [0.0]              # Dirección horizontal del movimiento (-1 para izquierda, 1 para derecha)
        self.speed = 2.0                    # Velocidad horizontal de la esfera
        self.x_velocity = 0.0               # Velocidad horizontal de la esfera

        # Parámetros físicos para simular el comportamiento de la esfera
        self.gravity = 11                   # Fuerza de la gravedad que afecta a la esfera
        self.min_bounce_threshold = 0.9     # Velocidad mínima para que ocurra un rebote
        self.ground_restitution = 0.5       # Coeficiente de restitución para colisiones con el suelo
        self.wall_restitution = 0.5         # Coeficiente de restitución para colisiones con las paredes
        self.obstacle_restitution = 0.83    # Coeficiente de restitución para colisiones con los obstáculos
        self.air_resistance = 0.998         # Coeficiente de resistencia del aire (fricción)
        self.ground_friction = 0.85         # Coeficiente de fricción al estar en el suelo

        self.locked = False                 # Estado que indica si controles están "bloqueados"
        self.on_ground = False              # Indica si la esfera está tocando el suelo

        self.score = 0                      # Puntaje actual del jugador
        self.high_score = 0                 # Récord de puntaje
        self.collided_objects = set()       # Conjunto de objetos con los que la esfera ha colisionado
        self.ready_to_restart = False       # Bandera para indicar que el juego está listo para reiniciarse

        self.last_movement_time = 0.0                  # Tiempo del último movimiento significativo de la esfera
        self.last_position = np.array([0.0, 0.0, 0.0]) # Última posición registrada para detectar softlock
        self.softlock_triggered = False                # Bandera que indica si se ha activado la detección de softlock

class MyCam(FreeCamera):
    """
    Clase personalizada para la cámara del juego, heredando de FreeCamera.
    Configura la dirección y velocidad de la cámara.
    """
    def __init__(self, position=np.array([0, 0, 0]), camera_type="perspective"):
        """
        Inicializa la cámara con una posición y tipo específicos.
        """
        super().__init__(position, camera_type)
        self.direction = np.array([0,0,0])  # Dirección de la cámara
        self.speed = 2                      # Velocidad de movimiento de la cámara

if __name__ == "__main__":
    # Inicializa el controlador de la ventana con las dimensiones y título
    controller = Controller(1000, 750, "Tarea 4: Lucky Ball - Pablo Reyes Pomés")
    
    # Define la ruta base para cargar los shaders
    root = os.path.dirname(__file__)

    # Carga el código fuente del shader de vértice para mallas con color e iluminación
    with open(root + "/shaders/color_mesh_lit.vert") as f:
        color_vertex_source_code = f.read()

    # Carga el código fuente del shader de fragmento para mallas con color e iluminación
    with open(root + "/shaders/color_mesh_lit.frag") as f:
        color_fragment_source_code = f.read()

    # Carga el código fuente del shader de vértice para mallas con textura e iluminación
    with open(root + "/shaders/textured_mesh_lit.vert") as f:
        texture_vertex_code = f.read()

    # Carga el código fuente del shader de fragmento para mallas con textura e iluminación
    with open(root + "/shaders/textured_mesh_lit.frag") as f:
        texture_fragment_code = f.read()

    # Crea el programa de shader para mallas texturizadas con iluminación
    texture_pipeline = ShaderProgram(
        Shader(texture_vertex_code, "vertex"),
        Shader(texture_fragment_code, "fragment")
    )

    # Crea el programa de shader para mallas con color sólido e iluminación
    vert_program = Shader(color_vertex_source_code, "vertex")
    frag_program = Shader(color_fragment_source_code, "fragment")
    pipeline = ShaderProgram(vert_program, frag_program)

    # Inicializa la cámara en una posición específica
    cam = MyCam([0, 0, 4.5])

    # Se comenta la inicialización del eje para depuración
    # axis = init_axis(cam)

    # Inicialización del grafo de escena principal
    world = SceneGraph(cam)

    # Nodo para la luz direccional del fondo al grafo de escena
    world.add_node(
        "fondo_light",
        light=DirectionalLight(ambient=[0.9, 0.9, 0.9], diffuse=[1.5, 1.5, 1.5], specular=[0.8, 0.8, 0.8]),
        pipeline=texture_pipeline,
        rotation=[0, np.pi, 0]  # Dirección de la luz hacia -Z (fondo de la escena)
    )

    # Carga la malla de la esfera desde un archivo .obj
    sphere = mesh_from_file(root + "/assets/sphere.obj")[0]['mesh']

    # Define el factor de repetición para la textura en las coordenadas U y V
    repeat_x = 6
    repeat_y = 8

    # Escala las coordenadas UV del cubo para repetir la textura
    uv_scaled = []
    for i in range(0, len(shapes.Cube["uv"]), 2):
        u = shapes.Cube["uv"][i] * repeat_x
        v = shapes.Cube["uv"][i+1] * repeat_y
        uv_scaled.extend([u, v])

    # Crea un modelo de cubo utilizando las coordenadas UV escaladas
    cube = Model(
        position_data=shapes.Cube["position"],
        uv_data=uv_scaled,
        normal_data=shapes.Cube["normal"],
        index_data=shapes.Cube["indices"]
    )

    # Se añade la esfera principal a la escena
    scale = 0.38  # Define la escala de la esfera, ajustable para pruebas
    world.add_node(
        "esfera",
        pipeline=pipeline,  # Utiliza el pipeline de color sólido con iluminación
        material=Material(diffuse=[0.2, 0.4, 1.0], ambient=[0.4, 0.4, 0.8], specular=[0.5, 0.5, 1.0], shininess=64.0),
        mesh=sphere,
        scale=[scale, scale, scale],
        position=[0, 3.0, 0]  # Posición inicial de la esfera
    )

    # Fuente de luz direccional a la escena, simulando el sol
    world.add_node(
        "sun",
        light=DirectionalLight(ambient=[0.2, 0.2, 0.2]), # Luz ambiental global
        pipeline=pipeline,
        rotation=[-np.pi / 4, -np.pi / 4, 0], # Rotación para definir la dirección de la luz
    )

    # Manager de colisiones para gestionar las interacciones entre objetos
    manager = colliders.CollisionManager()

    # Se define un collider para la esfera, utilizando una AABB (Axis-Aligned Bounding Box)
    half_size = scale / 2  # El tamaño del collider se ajusta a la escala de la esfera
    sphereCollider = colliders.AABB("esfera", [-half_size]*3, [half_size]*3)
    manager.add_collider(sphereCollider) # Añadir el collider de la esfera al manager

    world.update() # Actualiza el grafo de escena para aplicar las transformaciones iniciales
    manager.set_position("esfera", [0, 4.0, 0]) # Establece la posición inicial de la esfera en el manager de colisiones

    # Rutas a los archivos de modelo 3D para los obstáculos
    rock_path = root + "/assets/Rock_1_I_Color1.obj"
    tree_path = root + "/assets/Tree_1_A_Color1.obj"

    # Carga los datos de la malla de la roca desde el archivo
    rock_model_data = mesh_from_file(rock_path)[0]
    # Carga los datos de la malla del árbol desde el archivo
    tree_model_data = mesh_from_file(tree_path)[0]

    # Extrae la malla de la roca
    rock_mesh = rock_model_data["mesh"]
    # Extrae la malla del árbol
    tree_mesh = tree_model_data["mesh"]

    # Nodo base en el grafo de escena que agrupa todos los obstáculos
    world.add_node("obstacles")

    # Parámetros para la distribución de los obstáculos en la cuadrícula
    num_rows = 6                                # Número de filas de obstáculos
    num_cols = 5                                # Número de columnas de obstáculos
    spacing_x = 1.0                             # Espaciado horizontal entre obstáculos
    spacing_y = 1.0                             # Espaciado vertical entre obstáculos
    start_x = -((num_cols - 1) / 2) * spacing_x # Posición X inicial para centrar la cuadrícula
    start_y = 2.0                               # Posición Y inicial de la primera fila de obstáculos

    # Lista de colores para variar visualmente los obstáculos
    colors = [
        [0.2, 0.8, 0.2],  # Verde
        [0.2, 0.2, 0.8],  # Azul
        [0.8, 0.8, 0.2],  # Amarillo
        [0.8, 0.2, 0.8],  # Magenta
        [0.2, 0.8, 0.8],  # Cian
    ]

    # Conjunto para almacenar las posiciones de los obstáculos y evitar duplicados
    obstacle_positions = set()  
    # Itera sobre las filas y columnas para crear y posicionar los obstáculos
    for row in range(num_rows):
        for col in range(num_cols):
            idx = row * num_cols + col # Índice único para cada obstáculo
            name = f"obstacle_{idx}"   # Nombre único para el nodo del obstáculo

            # Aplica un offset en X a filas alternas para crear un patrón escalonado (como un tablero de Plinko)
            offset = spacing_x / 2 if row % 2 == 1 else 0.0
            pos_x = start_x + col * spacing_x + offset
            pos_y = start_y - row * spacing_y
            pos_z = 0 # Obstáculos están en el plano Z=0

            # No hay creación si ya existe un obstáculo en esta posición exacta (evitar superposiciones)
            if (round(pos_x, 2), round(pos_y, 2), pos_z) in obstacle_positions:
                continue
            obstacle_positions.add((round(pos_x, 2), round(pos_y, 2), pos_z)) # Añade la posición al conjunto

            # Alterna entre el modelo de roca y el modelo de árbol para los obstáculos
            if idx % 2 == 0:
                mesh = rock_mesh
            else:
                mesh = tree_mesh

            # Asigna un color de la lista a cada obstáculo de forma cíclica
            color = colors[idx % len(colors)]

            # Añade el nodo del obstáculo al grafo de escena
            world.add_node(
                name,
                attach_to="obstacles",            # Se adjunta al nodo "obstacles"
                pipeline=pipeline,                # Utiliza el pipeline de color sólido con iluminación
                material=Material(diffuse=color), # Define el material con el color asignado
                mesh=mesh,                        # Asigna la malla (roca o árbol)
                position=[pos_x, pos_y, pos_z],   # Posición del obstáculo
                scale=[0.3, 0.3, 0.3]             # Escala del obstáculo
            )

            # Crea un collider para cada obstáculo y lo añade al manager de colisiones
            collider = colliders.AABB(name, [-0.15, -0.15, -0.15], [0.15, 0.15, 0.15])
            manager.add_collider(collider)
            manager.set_position(name, [pos_x, pos_y, pos_z])

    # Se añade el nodo base para el tablero al grafo de escena
    world.add_node("tablero")

    # Dimensiones de la caja del tablero
    box_width = spacing_x * (num_cols + 1)
    box_height = spacing_y * (num_rows + 2)
    depth = 0.5

    # Carga la textura para el fondo del tablero
    background_texture = Texture(
        path=root + "/assets/background_texture.jpg",
        sWrapMode=GL_REPEAT, # Modo de envoltura horizontal para repetir la textura
        tWrapMode=GL_REPEAT  # Modo de envoltura vertical para repetir la textura
    )

    # Carga la textura de madera para las paredes
    wood_texture = Texture(
        path=root + "/assets/wood_texture.png",
        sWrapMode=GL_REPEAT, # Modo de envoltura horizontal para repetir
        tWrapMode=GL_REPEAT  # Modo de envoltura vertical para repetir
    )

    def add_wall(name, pos, scale, color=[0.6, 0.6, 0.6], collidable=True):
        """
        Función auxiliar para añadir una pared (representada por un cubo) a la escena.
        Puede ser colisionable o no.
        """
        world.add_node(
            name,
            attach_to="tablero",              # Se adjunta al nodo "tablero"
            pipeline=pipeline,                # Utiliza el pipeline de color sólido con iluminación
            material=Material(diffuse=color), # Define el material con el color especificado
            mesh=cube,                        # Asigna la malla de cubo
            position=pos,                     # Posición de la pared
            scale=scale                       # Escala de la pared
        )
        if collidable:
            # Si es colisionable, crea un collider AABB y lo añade al manager de colisiones
            collider = colliders.AABB(name, [-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])
            manager.add_collider(collider)
            manager.set_position(name, pos)

    # Crea un modelo de cubo con UVs escaladas específicamente para el fondo
    repeat_x = 1  # Factor de repetición horizontal de la textura del fondo
    repeat_y = 1  # Factor de repetición vertical de la textura del fondo

    uv_scaled_background = []
    # Escala las coordenadas UV del cubo para el fondo
    for i in range(0, len(shapes.Cube["uv"]), 2):
        u = shapes.Cube["uv"][i] * repeat_x
        v = shapes.Cube["uv"][i+1] * repeat_y
        uv_scaled_background.extend([u, v])

    # Crea el modelo de cubo para el fondo con las UVs escaladas
    cube_background = Model(
        position_data=shapes.Cube["position"],
        uv_data=uv_scaled_background,
        normal_data=shapes.Cube["normal"],
        index_data=shapes.Cube["indices"]
    )

    # Define factores de repetición para la textura de madera en los muros/techo/piso
    repeat_wood_x = 1
    repeat_wood_y = 1
    uv_scaled_wood = []
    # Escala las coordenadas UV del cubo para la madera
    for i in range(0, len(shapes.Cube["uv"]), 2):
        u = shapes.Cube["uv"][i] * repeat_wood_x
        v = shapes.Cube["uv"][i+1] * repeat_wood_y
        uv_scaled_wood.extend([u, v])

    # Crea el modelo de cubo para los elementos de madera con las UVs escaladas
    cube_wood = Model(
        position_data=shapes.Cube["position"],
        uv_data=uv_scaled_wood,
        normal_data=shapes.Cube["normal"],
        index_data=shapes.Cube["indices"]
    )

    # Crea y añade el fondo del tablero a la escena
    world.add_node(
        "fondo",
        attach_to="tablero",           # Se adjunta al nodo "tablero"
        pipeline=texture_pipeline,     # Utiliza el pipeline para texturas con iluminación
        material=Material(             # Define el material del fondo
            diffuse=[1.0, 1.0, 1.0],   # Componente difusa
            ambient=[0.9, 0.9, 0.9],   # Componente ambiental
            specular=[0.1, 0.1, 0.1]   # Componente especular
        ),
        mesh=cube_background,                 # Asigna el modelo de cubo con UVs de fondo
        position=[0, 0, -depth],              # Posición del fondo (detrás de los obstáculos)
        scale=[box_width, box_height, depth], # Escala del fondo para cubrir el área del tablero
        texture=background_texture            # Asigna la textura de fondo
    )

    # Crea y añade el piso del tablero con textura de madera
    world.add_node(
        "piso",
        attach_to="tablero",           # Se adjunta al nodo "tablero"
        pipeline=texture_pipeline,     # Utiliza el pipeline para texturas con iluminación
        material=Material(             # Define el material del piso
            diffuse=[2.0, 2.0, 2.0],   # Componente difusa
            ambient=[1.3, 1.3, 1.3],   # Componente ambiental
            specular=[0.2, 0.2, 0.2]   # Componente especular
        ),
        mesh=cube_wood,                                 # Asigna el modelo de cubo con UVs de madera
        position=[0, -box_height/2, 0],                 # Posición del piso (en la parte inferior)
        scale=[box_width + 1.02 * depth, depth, depth], # Escala del piso, ajustada para encajar
        texture=wood_texture                            # Asigna la textura de madera
    )

    # Crea y añade el techo del tablero con textura
    world.add_node(
        "techo",
        attach_to="tablero",           # Se adjunta al nodo "tablero"
        pipeline=texture_pipeline,     # Utiliza el pipeline para texturas con iluminación
        material=Material(             # Define el material del techo
            diffuse=[1.0, 1.0, 1.0],   # Componente difusa
            ambient=[1.3, 1.3, 1.3],   # Componente ambiental
            specular=[0.2, 0.2, 0.2]   # Componente especular
        ),
        mesh=cube_wood,                                 # Asigna el modelo de cubo con UVs de madera
        position=[0, box_height/2, 0],                  # Posición del techo (en la parte superior)
        scale=[box_width + 1.02 * depth, depth, depth], # Escala del techo
        texture=wood_texture                            # Asigna la textura de madera
    )

    # Crea y añade la pared izquierda del tablero con textura
    world.add_node(
        "pared_izq",
        attach_to="tablero",           # Se adjunta al nodo "tablero"
        pipeline=texture_pipeline,     # Utiliza el pipeline para texturas con iluminación
        material=Material(             # Define el material de la pared
            diffuse=[1.0, 1.0, 1.0],   # Componente difusa
            ambient=[1.3, 1.3, 1.3],   # Componente ambiental
            specular=[0.2, 0.2, 0.2]   # Componente especular
        ),
        mesh=cube_wood,                   # Asigna el modelo de cubo con UVs de madera
        position=[-box_width/2, 0, 0],    # Posición de la pared izquierda
        scale=[depth, box_height, depth], # Escala de la pared
        texture=wood_texture              # Asigna la textura de madera
    )

    # Crea y añade la pared derecha del tablero con textura
    world.add_node(
        "pared_der",
        attach_to="tablero",           # Se adjunta al nodo "tablero"
        pipeline=texture_pipeline,     # Utiliza el pipeline para texturas con iluminación
        material=Material(             # Define el material de la pared
            diffuse=[1.0, 1.0, 1.0],   # Componente difusa
            ambient=[1.3, 1.3, 1.3],   # Componente ambiental
            specular=[0.2, 0.2, 0.2]   # Componente especular
        ),
        mesh=cube_wood,                   # Asigna el modelo de cubo con UVs de madera
        position=[box_width/2, 0, 0],     # Posición de la pared derecha
        scale=[depth, box_height, depth], # Escala de la pared
        texture=wood_texture              # Asigna la textura de madera
    )


    # --- Elementos de Interfaz de Usuario (UI) ---
    # Etiqueta para mostrar el puntaje actual del jugador
    score_label = Label(
        text="Puntaje: 0",
        x=20,                       # Posición X (margen desde el borde izquierdo)
        y=controller.height - 30,   # Posición Y (margen desde la parte superior)
        anchor_x='left',            # Ancla el texto a la izquierda
        anchor_y='top',             # Ancla el texto a la parte superior
        color=(255, 255, 255, 255), # Color del texto (blanco opaco)
        font_size=16,               # Tamaño de la fuente
        batch=None                  # No se adjunta a un batch, se dibuja por separado
    )

    # Etiqueta para mostrar el récord de puntaje
    highscore_label = Label(
        text="Récord: 0",
        x=20,
        y=controller.height - 60,  
        anchor_x='left',
        anchor_y='top',
        color=(255, 255, 0, 255),  
        font_size=16,
        batch=None
    )

    # Etiqueta para mostrar el mensaje de reinicio
    restart_label = Label(
        text="Presiona 'ESPACIO' para reiniciar!",
        x=controller.width // 2,    
        y=60,                       
        anchor_x='center',          
        anchor_y='center',          
        color=(255, 255, 255, 220), 
        font_size=14,
        batch=None
    )

    # Etiqueta para mostrar el mensaje de softlock (atasco)
    softlock_label = Label(
        text="¿Atascado? Presiona 'ESPACIO' para reiniciar!",
        x=controller.width // 2,
        y=60,
        anchor_x='center',
        anchor_y='center',
        color=(255, 255, 255, 220),
        font_size=14,
        batch=None
    )


    # --- Funciones de Dibujado ---
    @controller.event
    def on_draw():
        """
        Función de dibujado principal, llamada en cada frame para renderizar la escena 3D y la interfaz de usuario 2D.
        """
        controller.clear()               # Limpia la pantalla
        glClearColor(0.1, 0.1, 0.2, 1.0) # Color de fondo (azul oscuro)
        glEnable(GL_DEPTH_TEST)          # Habilita la prueba de profundidad para asegurar el orden correcto de los objetos 3D

        # Dibujar la escena 3D primero
        world.draw() # Dibuja todos los nodos en el grafo de escena

        # Deshabilitar la prueba de profundidad para los elementos de la interfaz de usuario (UI)
        # Asegura que la UI se dibuje siempre encima de la escena 3D
        glDisable(GL_DEPTH_TEST)

        # Dibujar etiquetas de texto en 2D
        score_label.draw()     # Dibuja el puntaje actual
        highscore_label.draw() # Dibuja el récord de puntaje

        # Muestra el mensaje de reinicio si la condición 'ready_to_restart' es verdadera
        if controller.ready_to_restart:
            restart_label.draw()

        # Muestra el mensaje de softlock si se ha activado y el juego no está listo para reiniciar
        if controller.softlock_triggered and not controller.ready_to_restart:
            softlock_label.draw()

        # Rehabilitar la prueba de profundidad para el siguiente frame
        glEnable(GL_DEPTH_TEST)


    # --- Manejo de Eventos de Teclado ---
    @controller.event
    def on_key_press(symbol, modifiers):
        """
        Maneja los eventos de control con teclas.
        Incluye lógica para reiniciar el juego y controlar el movimiento de la esfera y la cámara (debug).
        """
        # Reinicio completo del juego si la esfera ha caído o si se ha activado el softlock
        if symbol == key.SPACE and (controller.ready_to_restart or controller.softlock_triggered):
            controller.softlock_triggered = False  # Reinicia la bandera de softlock
            controller.last_movement_time = controller.time # Actualiza el tiempo del último movimiento para la detección de softlock
            controller.last_position = np.array([0.0, 0.0, 0.0]) # Reinicia la última posición de la esfera

            # Restablece la posición y estado de la esfera a sus valores iniciales
            world["esfera"]["position"] = [0, 4.0, 0]
            manager.set_position("esfera", [0, 4.0, 0])
            controller.x_pos = 0
            controller.velocity = 0
            controller.x_velocity = 0
            controller.direction[0] = 0.0
            controller.jump = False
            controller.on_ground = False
            controller.locked = False
            controller.ready_to_restart = False
            controller.score = 0
            controller.collided_objects.clear() # Limpia el conjunto de objetos colisionados
            score_label.text = f"Puntaje: 0" # Reinicia el texto del puntaje en la UI

            # Restablece la posición inicial de la esfera tanto en el grafo de escena como en el manager de colisiones
            pos_inicial = [0, 3.0, 0]
            world["esfera"]["position"] = pos_inicial.copy()
            manager.set_position("esfera", pos_inicial.copy())
            controller.x_pos = pos_inicial[0]
            return # Termina la función después de reiniciar el juego

        # Bloquea la entrada de movimiento de la esfera mientras está en el aire (excepto para reiniciar)
        if controller.locked:
            return

        # Movimiento de la cámara (para debug en vista libre)
        if symbol == key.W:
            cam.direction[0] = 1
        if symbol == key.S:
            cam.direction[0] = -1
        if symbol == key.A:
            cam.direction[1] = 1
        if symbol == key.D:
            cam.direction[1] = -1

        # Soltando la esfera, que la libera para caer y rebotar
        if symbol == key.SPACE and not controller.jump:
            controller.velocity = 0.0    # Reinicia la velocidad vertical
            controller.jump = True       # Marca que la esfera se ha soltado
            controller.on_ground = False # Ya no está en el suelo
            controller.locked = True     # Bloquea el input de movimiento horizontal

        # Movimiento horizontal de la esfera (sólo si no se ha soltado aún)
        if symbol == key.LEFT and not controller.jump:
            controller.direction[0] = -1.0 # Establece dirección hacia la izquierda
        if symbol == key.RIGHT and not controller.jump:
            controller.direction[0] = 1.0  # Establece dirección hacia la derecha

        # Reinicio manual del juego con la tecla 'R'
        if symbol == key.R:
            # Restablece la posición y estado de la esfera
            world["esfera"]["position"] = [0, 4.0, 0]
            manager.set_position("esfera", [0, 4.0, 0])
            controller.x_pos = 0
            controller.velocity = 0
            controller.x_velocity = 0
            controller.jump = False
            controller.on_ground = False
            controller.locked = False
            controller.direction[0] = 0.0

    @controller.event
    def on_key_release(symbol, modifiers):
        """
        Maneja los eventos cuando se "sueltan" teclas.
        Resetea las direcciones de movimiento cuando las teclas correspondientes son liberadas.
        """
        # Ignora la liberación de teclas si el input está bloqueado
        if controller.locked:
            return
        # Resetea la dirección vertical de la cámara
        if symbol in [key.W, key.S]:
            cam.direction[0] = 0
        # Resetea la dirección horizontal de la cámara
        if symbol in [key.A, key.D]:
            cam.direction[1] = 0
        # Resetea la dirección horizontal de la esfera, solo si no está en el aire
        if symbol in [key.LEFT, key.RIGHT]:
            if not controller.jump:
                controller.direction[0] = 0.0


    # --- Funciones de Auxiliares de Física con Rebote Angular Realista ---
    def calculate_impact_point(sphere_pos, obstacle_pos, collision_type, normal):
        """
        Calcula el punto aproximado de impacto en la superficie del obstáculo.
        Depende del tipo de colisión (lateral, vertical, o en profundidad) y la normal de colisión.
        """
        if collision_type == 'lateral':
            # Para colisiones laterales, el punto de impacto se proyecta sobre la cara lateral del obstáculo
            impact_x = obstacle_pos[0] - (normal[0] * 0.2)  # 0.2 es la "mitad" del ancho del obstáculo
            impact_y = sphere_pos[1]                        # Mantener la coordenada Y de la esfera
            impact_z = sphere_pos[2]                        # Mantener la coordenada Z de la esfera
        elif collision_type == 'vertical':
            # Para colisiones verticales, el punto de impacto se proyecta sobre la cara superior/inferior del obstáculo
            impact_x = sphere_pos[0]                        # Mantener la coordenada X de la esfera
            impact_y = obstacle_pos[1] - (normal[1] * 0.2)  # 0.2 es la "mitad" de la altura del obstáculo
            impact_z = sphere_pos[2]                        # Mantener la coordenada Z de la esfera
        else:
            # Para colisiones en profundidad (eje Z), el punto de impacto se proyecta sobre la cara frontal/trasera
            impact_x = sphere_pos[0]
            impact_y = sphere_pos[1]
            impact_z = obstacle_pos[2] - (normal[2] * 0.2)

        return np.array([impact_x, impact_y, impact_z])

    def calculate_distance_from_center(impact_point, obstacle_pos, obstacle_bounds, collision_type):
        """
        Calcula la distancia normalizada del punto de impacto al centro del obstáculo.
        Retorna un valor entre 0 (centro del lado de impacto) y 1 (extremo del lado de impacto),
        lo que influye en la deflexión angular del rebote.
        """
        # Calcular las dimensiones reales del obstáculo a partir de sus límites
        obstacle_width = obstacle_bounds[1][0] - obstacle_bounds[0][0]  # Ancho = max_x - min_x
        obstacle_height = obstacle_bounds[1][1] - obstacle_bounds[0][1] # Alto = max_y - min_y

        if collision_type == 'lateral':
            # Para colisiones laterales, se mide la distancia vertical desde el centro del obstáculo
            center_y = obstacle_pos[1]
            impact_y = impact_point[1]
            distance = abs(impact_y - center_y)                     # Distancia absoluta desde el centro vertical
            max_distance = obstacle_height / 2                      # Máxima distancia posible (hasta el borde superior/inferior)
            normalized_distance = min(distance / max_distance, 1.0) # Normaliza a un valor entre 0 y 1

        elif collision_type == 'vertical':
            # Para colisiones verticales, se mide la distancia horizontal desde el centro del obstáculo
            center_x = obstacle_pos[0]
            impact_x = impact_point[0]
            distance = abs(impact_x - center_x)                     # Distancia absoluta desde el centro horizontal
            max_distance = obstacle_width / 2                       # Máxima distancia posible (hasta el borde izquierdo/derecho)
            normalized_distance = min(distance / max_distance, 1.0) # Normaliza a un valor entre 0 y 1

        else:
            # Para colisiones en profundidad (eje Z), se usa la distancia 2D en el plano XY
            center_2d = np.array([obstacle_pos[0], obstacle_pos[1]])
            impact_2d = np.array([impact_point[0], impact_point[1]])
            distance = np.linalg.norm(impact_2d - center_2d)                       # Distancia euclidiana en 2D
            max_distance = np.sqrt((obstacle_width/2)**2 + (obstacle_height/2)**2) # Distancia máxima (hasta la esquina)
            normalized_distance = min(distance / max_distance, 1.0)                # Normaliza a un valor entre 0 y 1

        return normalized_distance

    def get_collision_info(sphere_pos, obstacle_pos, sphere_bounds, obstacle_bounds):
        """
        Calcula información detallada de la colisión, incluyendo el punto de impacto, la normal de colisión,
        la penetración y la distancia del punto de impacto al centro del obstáculo.
        """
        # Calcula los límites globales de la esfera y el obstáculo
        sphere_min = np.array(sphere_pos) + np.array(sphere_bounds[0])
        sphere_max = np.array(sphere_pos) + np.array(sphere_bounds[1])
        obs_min = np.array(obstacle_pos) + np.array(obstacle_bounds[0])
        obs_max = np.array(obstacle_pos) + np.array(obstacle_bounds[1])

        # Calcula la superposición (overlap) en cada eje
        overlap_x = min(sphere_max[0] - obs_min[0], obs_max[0] - sphere_min[0])
        overlap_y = min(sphere_max[1] - obs_min[1], obs_max[1] - sphere_min[1])
        overlap_z = min(sphere_max[2] - obs_min[2], obs_max[2] - sphere_min[2])

        # Determina la dirección de menor penetración para encontrar la normal de colisión
        if overlap_x <= overlap_y and overlap_x <= overlap_z:
            # Colisión lateral (eje X)
            direction = 1.0 if sphere_pos[0] > obstacle_pos[0] else -1.0 # Determina si la esfera está a la derecha o izquierda del obstáculo
            normal = np.array([direction, 0.0, 0.0]) # La normal apunta en la dirección de la colisión
            penetration = overlap_x # La penetración es el overlap en el eje X
            collision_type = 'lateral'
        elif overlap_y <= overlap_z:
            # Colisión vertical (eje Y)
            direction = 1.0 if sphere_pos[1] > obstacle_pos[1] else -1.0 # Determina si la esfera está arriba o abajo
            normal = np.array([0.0, direction, 0.0]) # La normal apunta en la dirección Y
            penetration = overlap_y # La penetración es el overlap en el eje Y
            collision_type = 'vertical'
        else:
            # Colisión en profundidad (eje Z)
            direction = 1.0 if sphere_pos[2] > obstacle_pos[2] else -1.0 # Determina si la esfera está delante o detrás
            normal = np.array([0.0, 0.0, direction]) # La normal apunta en la dirección Z
            penetration = overlap_z # La penetración es el overlap en el eje Z
            collision_type = 'depth'

        # Calcula el punto de impacto y la distancia normalizada desde el centro del obstáculo
        impact_point = calculate_impact_point(sphere_pos, obstacle_pos, collision_type, normal)
        distance_from_center = calculate_distance_from_center(impact_point, obstacle_pos, obstacle_bounds, collision_type)

        return normal, penetration, collision_type, impact_point, distance_from_center

    def apply_collision_response(controller, normal, collision_type, obstacle_name, impact_point, distance_from_center):
        """
        Aplica la respuesta física a una colisión, incluyendo el cálculo del rebote,
        disipación de energía y deflexión angular basada en la posición de impacto.
        """
        # Selecciona el coeficiente de restitución (elasticidad del rebote) según el tipo de obstáculo
        if obstacle_name.startswith("pared") or obstacle_name in ["techo", "fondo"]:
            restitution = controller.wall_restitution      # Coeficiente para paredes, techo y fondo
        elif obstacle_name == "piso":
            restitution = controller.ground_restitution    # Coeficiente para el piso
        else:
            restitution = controller.obstacle_restitution  # Coeficiente para los obstáculos (rocas/árboles)

        # Crea un vector de velocidad combinado para la esfera
        velocity_vector = np.array([controller.x_velocity, controller.velocity, 0.0])

        # Calcula la componente de la velocidad en la dirección de la normal de colisión
        velocity_normal = np.dot(velocity_vector, normal)

        if velocity_normal < 0:  # Solo aplica la respuesta si la esfera se mueve hacia la superficie del obstáculo
            if abs(velocity_normal) < 0.2:
                return  # Si el impacto es muy débil, no se aplica ningún rebote para evitar mini rebotes insignificantes

            # Calcula el factor de deflexión, que depende de qué tan lejos del centro del obstáculo ocurrió el impacto
            # Un valor de 0.0 significa impacto en el centro, 1.0 significa impacto en el borde/esquina.
            deflection_factor = distance_from_center

            # Define el ángulo máximo de deflexión en radianes (aproximadamente 45 grados)
            max_deflection_angle = 0.48

            # Aplica disipación de energía dinámica: la esfera pierde más energía en rebotes lentos
            speed_magnitude = abs(velocity_normal)
            # El factor de disipación se ajusta para que las velocidades más bajas reduzcan más la restitución
            dissipation_factor = max(0.0, min(1.0, (speed_magnitude - 0.5) / 2.0))
            # La restitución efectiva se reduce basándose en este factor
            effective_restitution = restitution * (0.4 + 0.6 * dissipation_factor)

            # Calcula la nueva velocidad normal (rebotada) con la energía reducida
            new_velocity_normal = -velocity_normal * effective_restitution

            # Aplica un umbral mínimo de velocidad de rebote para hacer los rebotes más "pronunciados"
            if collision_type == 'lateral' and abs(new_velocity_normal) < 0.4:
                new_velocity_normal = 0.0  # Elimina el rebote lateral si es muy lento
            elif collision_type == 'vertical' and abs(new_velocity_normal) < 1.0:
                new_velocity_normal = np.sign(new_velocity_normal) * 1.0 # Asegura un rebote vertical mínimo

            # Calcula la velocidad tangencial (componente de la velocidad paralela a la superficie)
            velocity_tangent = velocity_vector - velocity_normal * normal
            # Aplica fricción a la velocidad tangencial, reduciéndola
            friction_factor = 0.9 if collision_type == 'vertical' else 0.95
            velocity_tangent *= friction_factor

            # Aplica deflexión angular basada en la posición de impacto
            if collision_type == 'lateral':
                # Para colisiones laterales (contra paredes X), se agrega una componente a la velocidad vertical (Y)
                sphere_pos = world["esfera"]["position"]
                obstacle_pos = world[obstacle_name]["position"]

                # Determina la dirección de deflexión: si el impacto está arriba del centro, rebota hacia arriba
                # Si el impacto está abajo del centro, rebota hacia abajo.
                deflection_direction = 1.0 if impact_point[1] > obstacle_pos[1] else -1.0

                # Calcula la magnitud de la deflexión angular
                deflection_magnitude = deflection_factor * max_deflection_angle * abs(new_velocity_normal)

                # Aplica la deflexión a la velocidad vertical de la esfera
                controller.velocity += deflection_direction * deflection_magnitude

            elif collision_type == 'vertical':
                # Para colisiones verticales (contra el piso o techo), se agrega una componente a la velocidad horizontal (X)
                sphere_pos = world["esfera"]["position"]
                obstacle_pos = world[obstacle_name]["position"]

                # Determina la dirección de deflexión: si el impacto está a la derecha del centro, rebota hacia la derecha
                # Si el impacto está a la izquierda del centro, rebota hacia la izquierda.
                deflection_direction = 1.0 if impact_point[0] > obstacle_pos[0] else -1.0

                # Calcula la magnitud de la deflexión angular
                deflection_magnitude = deflection_factor * max_deflection_angle * abs(new_velocity_normal)

                # Aplica la deflexión a la velocidad horizontal de la esfera
                controller.x_velocity += deflection_direction * deflection_magnitude

            # Reconstruye el vector de velocidad total después de la colisión
            new_velocity = new_velocity_normal * normal + velocity_tangent

            # Aplica las nuevas velocidades base
            base_x_velocity = new_velocity[0]
            base_y_velocity = new_velocity[1]

            # Combina las velocidades base con la deflexión angular ya aplicada
            # Aplicar la velocidad base solo si no fue afectada por la deflexión
            controller.x_velocity = base_x_velocity if collision_type != 'vertical' else controller.x_velocity
            controller.velocity = base_y_velocity if collision_type != 'lateral' else controller.velocity

            # Conservación de energía: limita la velocidad total para evitar un crecimiento excesivo
            total_speed = np.linalg.norm([controller.x_velocity, controller.velocity])

            MAX_SPEED = 6.5  # Define la velocidad máxima permitida para la esfera

            if total_speed > MAX_SPEED:
                scale = MAX_SPEED / total_speed # Calcula el factor de escalado para reducir la velocidad
                controller.x_velocity *= scale  # Escala la velocidad horizontal
                controller.velocity *= scale    # Escala la velocidad vertical

    def separate_objects(sphere_pos, normal, penetration):
        """
        Separa la esfera de un obstáculo con el que está penetrando para resolver la colisión.
        Mueve la esfera una distancia mínima a lo largo de la normal de colisión.
        """
        separation_distance = penetration + 1e-3   # Distancia de separación, con un pequeño margen para evitar nuevas colisiones
        sphere_pos += normal * separation_distance # Mueve la esfera en la dirección de la normal
        return sphere_pos

    def check_ground_contact(controller, sphere_pos):
        """
        Verifica si la esfera está en contacto con el suelo.
        Si la esfera toca el suelo y su velocidad vertical es muy baja, la detiene.
        Si la velocidad es suficiente, aplica un rebote.
        """
        # Define el nivel del suelo, ajustado para el radio de la esfera
        ground_level = -box_height / 2 + 0.35

        if sphere_pos[1] <= ground_level:    # Si la esfera está en o por debajo del nivel del suelo
            if controller.velocity <= 0:     # Solo si la esfera está cayendo o ya está detenida verticalmente
                sphere_pos[1] = ground_level # Clampa la posición de la esfera al nivel del suelo

                # Si la velocidad vertical es muy baja, se considera que la esfera se ha detenido en el suelo
                if abs(controller.velocity) < controller.min_bounce_threshold:
                    controller.velocity = 0     # Detiene la velocidad vertical
                    controller.jump = False     # Resetea el estado de salto
                    controller.on_ground = True # Marca que la esfera está en el suelo

                    # Aplica fricción al movimiento horizontal para simular desaceleración en el suelo
                    controller.x_velocity *= controller.ground_friction

                    # Si la velocidad horizontal también es muy baja, se considera que la esfera se ha detenido completamente
                    if abs(controller.x_velocity) < 0.2:
                        controller.x_velocity = 0.0        # Detiene la velocidad horizontal
                        controller.ready_to_restart = True # Marca que el juego está listo para reiniciar (esfera detenida)

                else:
                    # Si la velocidad es suficiente, aplica un rebote en el suelo

                    # Invierte la dirección de la velocidad y reduce su magnitud por la restitución
                    controller.velocity = abs(controller.velocity) * controller.ground_restitution
                    # La esfera ya no está en el suelo (está rebotando)
                    controller.on_ground = False 

                return True # Retorna True indicando que hubo contacto con el suelo
        else:
            controller.on_ground = False # Si la esfera está por encima del nivel del suelo, no está en contacto

        return False # Retorna False si no hubo contacto con el suelo


    # --- Función de Actualización Principal ---
    def update(dt):
        """
        Función principal de actualización del juego, llamada en cada frame.
        Gestiona la física (gravedad, colisiones, rebotes), el movimiento de la esfera,
        la lógica del puntaje, la detección de softlock y la actualización de la UI.
        """
        controller.time += dt # Actualiza el tiempo total transcurrido en el juego
        world.update()        # Actualiza el grafo de escena para recalcular las transformaciones de todos los nodos
        # axis.update()       # Se comenta la actualización del eje para depuración

        pos = world["esfera"]["position"].copy() # Obtiene la posición actual de la esfera

        # Aplica movimiento horizontal solo si el control de la esfera no está bloqueado
        if not controller.locked:
            controller.x_velocity = controller.direction[0] * controller.speed

        # Aplica resistencia del aire a la velocidad horizontal si la esfera está en el aire
        if controller.jump:
            controller.x_velocity *= controller.air_resistance

        # Actualiza la posición horizontal de la esfera
        controller.x_pos += controller.x_velocity * dt
        pos[0] = controller.x_pos
        # Fuerza la coordenada Z a 0 para mantener la esfera en el plano de juego (más fácil restringir el movimiento)
        pos[2] = 0.0

        # Aplica gravedad y actualiza la posición vertical solo si la esfera se ha soltado (está en el aire)
        if controller.jump:
            controller.velocity -= controller.gravity * dt # Aplica la aceleración de la gravedad
            pos[1] += controller.velocity * dt             # Actualiza la posición vertical con la velocidad actual

        # Actualiza la posición de la esfera en el grafo de escena y en el manager de colisiones
        world["esfera"]["position"] = pos.copy()
        manager.set_position("esfera", pos)

        # Verifica colisión con el suelo primero para priorizarla
        if check_ground_contact(controller, pos):
            world["esfera"]["position"] = pos.copy() # Asegura que la posición se actualice tras el contacto con el suelo
            manager.set_position("esfera", pos)

        # Verifica colisiones con otros objetos en la escena
        collisions = manager.check_collision("esfera")
        if collisions: # Si hay colisiones
            for collision_name in collisions:  # Itera sobre los nombres de los objetos con los que la esfera ha colisionado
                if collision_name == "esfera": # Ignora colisiones de la esfera consigo misma
                    continue

                # Obtener información del obstáculo involucrado en la colisión
                if collision_name not in world: # Verifica que el nodo del obstáculo aún exista en el grafo de escena
                    continue

                obstacle_pos = world[collision_name]["position"] # Obtiene la posición del obstáculo

                # Obtener los colliders de la esfera y el obstáculo
                sphere_collider = None
                obstacle_collider = None

                for collider in manager.colliders:
                    if collider.name == "esfera":
                        sphere_collider = collider
                    elif collider.name == collision_name:
                        obstacle_collider = collider

                if not sphere_collider or not obstacle_collider: # Si no se encuentran los colliders, continúa
                    continue

                # Calcula la información detallada de la colisión (normal, penetración, tipo, punto de impacto, distancia desde el centro)
                normal, penetration, collision_type, impact_point, distance_from_center = get_collision_info(
                    pos, obstacle_pos,
                    [sphere_collider.minSize, sphere_collider.maxSize],    # Límites de la AABB de la esfera
                    [obstacle_collider.minSize, obstacle_collider.maxSize] # Límites de la AABB del obstáculo
                )

                # Separa los objetos para resolver la penetración
                pos = separate_objects(pos, normal, penetration)
                controller.x_pos = pos[0] # Actualiza la posición horizontal de la esfera

                # Aplica la respuesta de colisión, incluyendo el cálculo del rebote y la deflexión angular
                apply_collision_response(controller, normal, collision_type, collision_name, impact_point, distance_from_center)

                # Lógica del puntaje: incrementa el puntaje si la colisión es con un obstáculo nuevo
                if collision_name.startswith("obstacle_") and collision_name not in controller.collided_objects:
                    controller.collided_objects.add(collision_name)               # Añade el obstáculo al conjunto de colisionados
                    controller.score += 1                                         # Incrementa el puntaje
                    score_label.text = f"Puntaje: {controller.score}"             # Actualiza la etiqueta del puntaje en la UI
                    if controller.score > controller.high_score:                  # Si el puntaje actual supera el récord
                        controller.high_score = controller.score                  # Actualiza el récord
                        highscore_label.text = f"Récord: {controller.high_score}" # Actualiza la etiqueta del récord

                # Actualiza la posición final de la esfera en el mundo y en el manager de colisiones después de la colisión
                world["esfera"]["position"] = pos.copy()
                manager.set_position("esfera", pos)

                # Solo se procesa una colisión por frame para evitar comportamientos inestables
                break

        # Limita la posición horizontal de la esfera para que no salga del tablero y aplica rebote en las paredes laterales
        margin = 0.48                      # Margen de la pared para la colisión
        if pos[0] < -box_width/2 + margin: # Si la esfera está a la izquierda del límite
            pos[0] = -box_width/2 + margin # Clampa la posición al límite
            controller.x_pos = pos[0]      # Sincroniza la posición horizontal del controlador
            controller.x_velocity = abs(controller.x_velocity) * controller.wall_restitution # Invierte la velocidad horizontal y aplica restitución
        elif pos[0] > box_width/2 - margin: # Si la esfera está a la derecha del límite
            pos[0] = box_width/2 - margin   # Clampa la posición al límite
            controller.x_pos = pos[0]       # Sincroniza la posición horizontal del controlador
            controller.x_velocity = -abs(controller.x_velocity) * controller.wall_restitution # Invierte la velocidad horizontal y aplica restitución

        # Cancela el movimiento lateral si es muy pequeño y la esfera está cerca de los bordes, para evitar vibraciones o movimientos mínimos
        if abs(controller.x_velocity) < 0.2:
            if abs(pos[0] - (-box_width/2 + margin)) < 1e-2 or abs(pos[0] - (box_width/2 - margin)) < 1e-2:
                controller.x_velocity = 0.0


        # --- Detector de Softlock (Atasco) ---
        pos_actual = np.array(world["esfera"]["position"])                # Obtiene la posición actual de la esfera
        distancia = np.linalg.norm(pos_actual - controller.last_position) # Calcula la distancia movida desde la última vez

        # Si la esfera se ha movido una distancia significativa, reinicia el temporizador de softlock
        if distancia > 0.05:
            controller.last_movement_time = controller.time # Actualiza el tiempo del último movimiento
            controller.last_position = pos_actual.copy()    # Actualiza la última posición registrada
            controller.softlock_triggered = False           # Desactiva la flag de softlock

        # Si no se ha movido lo suficiente en un tiempo determinado y el juego no está listo para reiniciar
        elif controller.time - controller.last_movement_time > 5.0 and not controller.ready_to_restart:
            controller.softlock_triggered = True # Activación de la bandera de softlock

        # Asegura que la posición final de la esfera se actualice en el mundo y en el manager de colisiones
        world["esfera"]["position"] = pos.copy()
        manager.set_position("esfera", pos)

    
    clock.schedule_interval(update, 1 / 60) # Programa la función 'update' para que se ejecute 60 veces por segundo
    run() # Inicia el bucle de eventos de Pyglet
