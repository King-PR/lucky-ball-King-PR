from pyglet.graphics.shader import Shader, ShaderProgram
from pyglet.window import Window, key
from pyglet.gl import *
from pyglet.app import run
from pyglet import math
from pyglet import clock
from OpenGL.GL import GL_REPEAT


import sys, os
import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from utils.helpers import init_axis, mesh_from_file, init_pipeline
from utils.camera import FreeCamera
from utils.scene_graph import SceneGraph
from utils import shapes
from utils.drawables import (
    Texture,
    Model,
    SpotLight,
    PointLight,
    DirectionalLight,
    Material,
)

from utils import colliders

##############################################################################################################
############################################## TEMPLATE TAREA 4 ##############################################
##############################################################################################################

# Controller mejorado con física de pinball
class Controller(Window):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.time = 0
        self.velocity = 0.0     # velocidad vertical
        self.jump = False       # indica si está en el aire
        self.x_pos = 0.0        # posición horizontal
        self.direction = [0.0]  # dirección horizontal (-1 izquierda, 1 derecha)
        self.speed = 2.0        # velocidad horizontal
        self.x_velocity = 0.0   # Velocidad horizontal separada
        
        # Parámetros físicos mejorados
        self.gravity = 11     # Gravedad más fuerte
        self.min_bounce_threshold = 0.9  # Velocidad mínima para rebotar
        self.ground_restitution = 0.5    # Coeficiente de restitución del suelo
        self.wall_restitution = 0.5      # Coeficiente para paredes
        self.obstacle_restitution = 0.92  # Coeficiente para obstáculos
        self.air_resistance = 0.998      # Resistencia del aire
        self.ground_friction = 0.85      # Fricción en el suelo
        
        self.locked = False
        self.on_ground = False

class MyCam(FreeCamera):
    def __init__(self, position=np.array([0, 0, 0]), camera_type="perspective"):
        super().__init__(position, camera_type)
        self.direction = np.array([0,0,0])
        self.speed = 2

if __name__ == "__main__":

    controller = Controller(800, 600, "Tarea 4 - Pinball Physics")
    controller.set_exclusive_mouse(True)

    # Shaders de color
    root = os.path.dirname(__file__)
    with open(root +  "/shaders/color_mesh_lit.vert") as f:
        color_vertex_source_code = f.read()

    with open(root +  "/shaders/color_mesh_lit.frag") as f:
        color_fragment_source_code = f.read()

    # Cargar shaders para texturas con iluminación
    with open(root + "/shaders/textured_mesh_lit.vert") as f:
        texture_vertex_code = f.read()

    with open(root + "/shaders/textured_mesh_lit.frag") as f:
        texture_fragment_code = f.read()

    texture_pipeline = ShaderProgram(
        Shader(texture_vertex_code, "vertex"),
        Shader(texture_fragment_code, "fragment")
    )

    #Se define el pipeline
    vert_program = Shader(color_vertex_source_code, "vertex")
    frag_program = Shader(color_fragment_source_code, "fragment")
    pipeline = ShaderProgram(vert_program, frag_program)

    cam = MyCam([0, 0, 4.5])

    # Axis para debuguear
    # axis = init_axis(cam)

    # Grafo inicial
    world = SceneGraph(cam)

    world.add_node(
        "fondo_light",
        light=DirectionalLight(ambient=[0.9, 0.9, 0.9], diffuse=[1.5, 1.5, 1.5], specular=[0.8, 0.8, 0.8]),
        pipeline=texture_pipeline,
        rotation=[0, np.pi, 0]  # dirección hacia -Z (fondo)
    )

    # Meshes
    sphere = mesh_from_file(root + "/assets/sphere.obj")[0]['mesh']
    
    # Factor para repetir la textura
    repeat_x = 6
    repeat_y = 8

    uv_scaled = []
    for i in range(0, len(shapes.Cube["uv"]), 2):
        u = shapes.Cube["uv"][i] * repeat_x
        v = shapes.Cube["uv"][i+1] * repeat_y
        uv_scaled.extend([u, v])

    cube = Model(
        position_data=shapes.Cube["position"],
        uv_data=uv_scaled,
        normal_data=shapes.Cube["normal"],
        index_data=shapes.Cube["indices"]
    )

    # Se añaden a la escena
    scale = 0.38  # puedes probar con 0.45 o 0.5 si lo deseas
    world.add_node(
        "esfera",
        pipeline=pipeline,
        material=Material(diffuse=[1.0, 0.2, 0.2]),  # Color rojo para la esfera
        mesh=sphere,
        scale=[scale, scale, scale],
        position=[0, 3.0, 0]  # Posición inicial más alta
    )

    world.add_node(
        "sun",
        light=DirectionalLight(ambient=[0.2, 0.2, 0.2]),
        pipeline=pipeline,
        rotation=[-np.pi / 4, -np.pi / 4, 0],
    )

    # Creamos un manager de collisions
    manager = colliders.CollisionManager()

    # Collider para la esfera
    half_size = scale / 2  # Acorde al nuevo scale que uses
    sphereCollider = colliders.AABB("esfera", [-half_size]*3, [half_size]*3)
    manager.add_collider(sphereCollider)

    world.update()
    manager.set_position("esfera", [0, 4.0, 0])

    # Rutas a modelos
    rock_path = root + "/assets/Rock_1_I_Color1.obj"
    tree_path = root + "/assets/Tree_1_A_Color1.obj"

    # Meshes
    rock_model_data = mesh_from_file(rock_path)[0]
    tree_model_data = mesh_from_file(tree_path)[0]

    rock_mesh = rock_model_data["mesh"]
    
    tree_mesh = tree_model_data["mesh"]
    
    # Nodo base que agrupa obstáculos
    world.add_node("obstacles")

    # Parámetros de distribución
    num_rows = 6
    num_cols = 5
    spacing_x = 1.0
    spacing_y = 1.0
    start_x = -((num_cols - 1) / 2) * spacing_x
    start_y = 2.0

    # Crear obstáculos con colores variados
    colors = [
        [0.2, 0.8, 0.2],  # Verde
        [0.2, 0.2, 0.8],  # Azul
        [0.8, 0.8, 0.2],  # Amarillo
        [0.8, 0.2, 0.8],  # Magenta
        [0.2, 0.8, 0.8],  # Cian
    ]

    obstacle_positions = set()  # Para evitar duplicados exactos
    for row in range(num_rows):
        for col in range(num_cols):
            idx = row * num_cols + col
            name = f"obstacle_{idx}"

            offset = spacing_x / 2 if row % 2 == 1 else 0.0
            pos_x = start_x + col * spacing_x + offset
            pos_y = start_y - row * spacing_y
            pos_z = 0

            # ⚠️ Skip if ya hay uno en esta posición exacta
            if (round(pos_x, 2), round(pos_y, 2), pos_z) in obstacle_positions:
                continue
            obstacle_positions.add((round(pos_x, 2), round(pos_y, 2), pos_z))

            # Alternamos modelo
            if idx % 2 == 0:
                mesh = rock_mesh
            else:
                mesh = tree_mesh

            color = colors[idx % len(colors)]

            world.add_node(
                name,
                attach_to="obstacles",
                pipeline=pipeline,
                material=Material(diffuse=color),
                mesh=mesh,
                position=[pos_x, pos_y, pos_z],
                scale=[0.3, 0.3, 0.3]
            )

            # Collider para cada obstáculo
            collider = colliders.AABB(name, [-0.15, -0.15, -0.15], [0.15, 0.15, 0.15])
            manager.add_collider(collider)
            manager.set_position(name, [pos_x, pos_y, pos_z])


    # Tablero como caja
    world.add_node("tablero")

    # Tamaño de la caja
    box_width = spacing_x * (num_cols + 1)
    box_height = spacing_y * (num_rows + 2)
    depth = 0.5

    # Cargar textura para el fondo del tablero
    background_texture = Texture(
        path=root + "/assets/background_texture.png",
        sWrapMode=GL_REPEAT,
        tWrapMode=GL_REPEAT
    )

    glBindTexture(GL_TEXTURE_2D, background_texture.id)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
    glBindTexture(GL_TEXTURE_2D, 0)

    def add_wall(name, pos, scale, color=[0.6, 0.6, 0.6], collidable=True):
        world.add_node(
            name,
            attach_to="tablero",
            pipeline=pipeline,
            material=Material(diffuse=color),
            mesh=cube,
            position=pos,
            scale=scale
        )
        if collidable:
            collider = colliders.AABB(name, [-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])
            manager.add_collider(collider)
            manager.set_position(name, pos)


    # Crear un cubo con UVs escaladas específicamente para el fondo
    repeat_x = 6  # o más si quieres que se repita más veces horizontalmente
    repeat_y = 8  # o más para repetir más veces verticalmente

    uv_scaled_background = []
    for i in range(0, len(shapes.Cube["uv"]), 2):
        u = shapes.Cube["uv"][i] * repeat_x
        v = shapes.Cube["uv"][i+1] * repeat_y
        uv_scaled_background.extend([u, v])

    cube_background = Model(
        position_data=shapes.Cube["position"],
        uv_data=uv_scaled_background,
        normal_data=shapes.Cube["normal"],
        index_data=shapes.Cube["indices"]
    )

    # Crear paredes
    world.add_node(
        "fondo",
        attach_to="tablero",
        pipeline=texture_pipeline,
        material=Material(
            diffuse=[1.0, 1.0, 1.0],
            ambient=[0.9, 0.9, 0.9],
            specular=[0.1, 0.1, 0.1]
        ),
        mesh=cube_background,  # ✅ Usa el cubo con UVs repetidas
        position=[0, 0, -depth],
        scale=[box_width, box_height, depth],
        texture=background_texture
    )

    add_wall("piso", [0, -box_height/2, 0], [box_width, depth, depth], [0.4, 0.4, 0.4], collidable=False)
    add_wall("techo", [0, box_height/2, 0], [box_width, depth, depth], collidable=True)
    
    madera = [0.55, 0.27, 0.07]  # Marrón madera
    add_wall("pared_izq", [-box_width/2, 0, 0], [depth, box_height, depth], color=madera, collidable=False)
    add_wall("pared_der", [box_width/2, 0, 0], [depth, box_height, depth], color=madera, collidable=False)

    # DRAW
    @controller.event
    def on_draw():
        controller.clear()
        glClearColor(0.1, 0.1, 0.2, 1.0)  # Fondo más oscuro
        glEnable(GL_DEPTH_TEST)
        world.draw()
        # axis.draw()

    # EVENTOS DE TECLADO
    @controller.event
    def on_key_press(symbol, modifiers):
        if controller.locked:
            return  # Bloquea todo input si ya está en caída
        if symbol == key.W:
            cam.direction[0] = 1
        if symbol == key.S:
            cam.direction[0] = -1
        if symbol == key.A:
            cam.direction[1] = 1
        if symbol == key.D:
            cam.direction[1] = -1

        if symbol == key.SPACE and not controller.jump:
            controller.velocity = 0.0  # Sin impulso inicial: cae naturalmente
            controller.jump = True
            controller.on_ground = False
            controller.locked = True  # Desactiva controles

        if symbol == key.LEFT and not controller.jump:
            controller.direction[0] = -1.0
        if symbol == key.RIGHT and not controller.jump:
            controller.direction[0] = 1.0

        # Reset de la esfera
        if symbol == key.R:
            world["esfera"]["position"] = [0, 4.0, 0]
            manager.set_position("esfera", [0, 4.0, 0])
            controller.x_pos = 0
            controller.velocity = 0
            controller.x_velocity = 0
            controller.jump = False
            controller.on_ground = False
            controller.locked = False

    @controller.event
    def on_key_release(symbol, modifiers):
        if controller.locked:
            return
        if symbol in [key.W, key.S]:
            cam.direction[0] = 0
        if symbol in [key.A, key.D]:
            cam.direction[1] = 0
        if symbol in [key.LEFT, key.RIGHT]:
            if not controller.jump:
                controller.direction[0] = 0.0

    # FUNCIONES DE FÍSICA MEJORADAS CON REBOTE ANGULAR REALISTA
    def calculate_impact_point(sphere_pos, obstacle_pos, collision_type, normal):
        """
        Calcula el punto aproximado de impacto en la superficie del obstáculo
        """
        if collision_type == 'lateral':
            # Para colisiones laterales, el punto de impacto está en la cara lateral
            impact_x = obstacle_pos[0] - (normal[0] * 0.2)  # 0.2 es la mitad del ancho del obstáculo
            impact_y = sphere_pos[1]  # Mantener la Y de la esfera
            impact_z = sphere_pos[2]  # Mantener la Z de la esfera
        elif collision_type == 'vertical':
            # Para colisiones verticales, el punto de impacto está en la cara superior/inferior
            impact_x = sphere_pos[0]  # Mantener la X de la esfera
            impact_y = obstacle_pos[1] - (normal[1] * 0.2)  # 0.2 es la mitad de la altura del obstáculo
            impact_z = sphere_pos[2]  # Mantener la Z de la esfera
        else:
            # Para colisiones en profundidad
            impact_x = sphere_pos[0]
            impact_y = sphere_pos[1]
            impact_z = obstacle_pos[2] - (normal[2] * 0.2)
        
        return np.array([impact_x, impact_y, impact_z])

    def calculate_distance_from_center(impact_point, obstacle_pos, obstacle_bounds, collision_type):
        """
        Calcula qué tan lejos del centro del obstáculo ocurrió el impacto
        Retorna un valor normalizado entre 0 (centro) y 1 (esquina/borde)
        """
        # Calcular las dimensiones del obstáculo
        obstacle_width = obstacle_bounds[1][0] - obstacle_bounds[0][0]  # max_x - min_x
        obstacle_height = obstacle_bounds[1][1] - obstacle_bounds[0][1]  # max_y - min_y
        
        if collision_type == 'lateral':
            # Para colisiones laterales, medir distancia vertical desde el centro
            center_y = obstacle_pos[1]
            impact_y = impact_point[1]
            distance = abs(impact_y - center_y)
            max_distance = obstacle_height / 2
            normalized_distance = min(distance / max_distance, 1.0)
            
        elif collision_type == 'vertical':
            # Para colisiones verticales, medir distancia horizontal desde el centro
            center_x = obstacle_pos[0]
            impact_x = impact_point[0]
            distance = abs(impact_x - center_x)
            max_distance = obstacle_width / 2
            normalized_distance = min(distance / max_distance, 1.0)
            
        else:
            # Para colisiones en profundidad, usar distancia 2D
            center_2d = np.array([obstacle_pos[0], obstacle_pos[1]])
            impact_2d = np.array([impact_point[0], impact_point[1]])
            distance = np.linalg.norm(impact_2d - center_2d)
            max_distance = np.sqrt((obstacle_width/2)**2 + (obstacle_height/2)**2)
            normalized_distance = min(distance / max_distance, 1.0)
        
        return normalized_distance

    def get_collision_info(sphere_pos, obstacle_pos, sphere_bounds, obstacle_bounds):
        """
        Calcula información detallada de la colisión incluyendo punto de impacto y distancia del centro
        """
        sphere_min = np.array(sphere_pos) + np.array(sphere_bounds[0])
        sphere_max = np.array(sphere_pos) + np.array(sphere_bounds[1])
        obs_min = np.array(obstacle_pos) + np.array(obstacle_bounds[0])
        obs_max = np.array(obstacle_pos) + np.array(obstacle_bounds[1])
        
        # Calcular overlaps
        overlap_x = min(sphere_max[0] - obs_min[0], obs_max[0] - sphere_min[0])
        overlap_y = min(sphere_max[1] - obs_min[1], obs_max[1] - sphere_min[1])
        overlap_z = min(sphere_max[2] - obs_min[2], obs_max[2] - sphere_min[2])
        
        # Determinar la dirección de menor penetración
        if overlap_x <= overlap_y and overlap_x <= overlap_z:
            # Colisión lateral
            direction = 1.0 if sphere_pos[0] > obstacle_pos[0] else -1.0
            normal = np.array([direction, 0.0, 0.0])
            penetration = overlap_x
            collision_type = 'lateral'
        elif overlap_y <= overlap_z:
            # Colisión vertical
            direction = 1.0 if sphere_pos[1] > obstacle_pos[1] else -1.0
            normal = np.array([0.0, direction, 0.0])
            penetration = overlap_y
            collision_type = 'vertical'
        else:
            # Colisión en profundidad
            direction = 1.0 if sphere_pos[2] > obstacle_pos[2] else -1.0
            normal = np.array([0.0, 0.0, direction])
            penetration = overlap_z
            collision_type = 'depth'
        
        # Calcular punto de impacto y distancia al centro
        impact_point = calculate_impact_point(sphere_pos, obstacle_pos, collision_type, normal)
        distance_from_center = calculate_distance_from_center(impact_point, obstacle_pos, obstacle_bounds, collision_type)
        
        return normal, penetration, collision_type, impact_point, distance_from_center

    # FUNCIÓN CORREGIDA - Reemplazar en tu código
    def apply_collision_response(controller, normal, collision_type, obstacle_name, impact_point, distance_from_center):
        """
        Aplica la respuesta física a una colisión con rebote angular basado en posición de impacto
        """
        # Seleccionar coeficiente de restitución según el tipo de objeto
        if obstacle_name.startswith("pared") or obstacle_name in ["techo", "fondo"]:
            restitution = controller.wall_restitution
        elif obstacle_name == "piso":
            restitution = controller.ground_restitution
        else:
            restitution = controller.obstacle_restitution
        
        # Calcular velocidades antes de la colisión
        velocity_vector = np.array([controller.x_velocity, controller.velocity, 0.0])
        
        # Producto punto para obtener velocidad en dirección de la normal
        velocity_normal = np.dot(velocity_vector, normal)
        
        if velocity_normal < 0:  # Solo aplicar si se está moviendo hacia la superficie
            if abs(velocity_normal) < 0.2:
                return  # impacto muy débil → no hacer nada
            
            # Calcular factor de deflexión basado en distancia del centro
            # Entre más lejos del centro (0.0), más deflexión angular (hasta 1.0)
            deflection_factor = distance_from_center
            
            # Intensidad máxima de deflexión (ajustable)
            max_deflection_angle = 0.48  # Radianes (~45 grados máximo)
            
            # Disipación dinámica: entre más lento rebota, más pierde energía
            speed_magnitude = abs(velocity_normal)

            # Cuánto reducir la restitución si el rebote es lento
            # Por ejemplo: si va a 1.0, se reduce a un 60%; si va a 2.0, solo baja un 10%
            dissipation_factor = max(0.0, min(1.0, (speed_magnitude - 0.5) / 2.0))  # entre 0 y 1
            effective_restitution = restitution * (0.4 + 0.6 * dissipation_factor)

            # Nuevo rebote con energía reducida
            new_velocity_normal = -velocity_normal * effective_restitution

            
            # Aplicar un mínimo de velocidad para rebotes más vistosos
            if collision_type == 'lateral' and abs(new_velocity_normal) < 0.4:
                new_velocity_normal = 0.0  # Sin rebote forzado lateral si es muy lento
            elif collision_type == 'vertical' and abs(new_velocity_normal) < 1.0:
                new_velocity_normal = np.sign(new_velocity_normal) * 1.0
            
            # Calcular velocidad tangencial (deslizamiento)
            velocity_tangent = velocity_vector - velocity_normal * normal
            friction_factor = 0.9 if collision_type == 'vertical' else 0.95
            velocity_tangent *= friction_factor
            
            # Aplicar deflexión angular basada en posición de impacto
            if collision_type == 'lateral':
                # Para colisiones laterales, agregar componente vertical
                sphere_pos = world["esfera"]["position"]
                obstacle_pos = world[obstacle_name]["position"]
                
                # CORREGIDO: Determinar dirección de deflexión 
                # Si el impacto está ARRIBA del centro, rebotar hacia ARRIBA
                # Si el impacto está ABAJO del centro, rebotar hacia ABAJO
                deflection_direction = 1.0 if impact_point[1] > obstacle_pos[1] else -1.0
                
                # Calcular magnitud de deflexión
                deflection_magnitude = deflection_factor * max_deflection_angle * abs(new_velocity_normal)
                
                # Aplicar deflexión a la velocidad vertical
                controller.velocity += deflection_direction * deflection_magnitude
                
            elif collision_type == 'vertical':
                # Para colisiones verticales, agregar componente horizontal
                sphere_pos = world["esfera"]["position"]
                obstacle_pos = world[obstacle_name]["position"]
                
                # CORREGIDO: Determinar dirección de deflexión
                # Si el impacto está a la DERECHA del centro, rebotar hacia la DERECHA
                # Si el impacto está a la IZQUIERDA del centro, rebotar hacia la IZQUIERDA
                deflection_direction = 1.0 if impact_point[0] > obstacle_pos[0] else -1.0
                
                # Calcular magnitud de deflexión
                deflection_magnitude = deflection_factor * max_deflection_angle * abs(new_velocity_normal)
                
                # Aplicar deflexión a la velocidad horizontal
                controller.x_velocity += deflection_direction * deflection_magnitude
            
            # Reconstruir el vector de velocidad base
            new_velocity = new_velocity_normal * normal + velocity_tangent
            
            # Aplicar las nuevas velocidades base
            base_x_velocity = new_velocity[0]
            base_y_velocity = new_velocity[1]
            
            # Combinar velocidades base con deflexión (ya aplicada arriba)
            controller.x_velocity = base_x_velocity if collision_type != 'vertical' else controller.x_velocity
            controller.velocity = base_y_velocity if collision_type != 'lateral' else controller.velocity
            
            # Conservación de energía: limitar velocidad total para evitar efecto flipper
            total_speed = np.linalg.norm([controller.x_velocity, controller.velocity])

            MAX_SPEED = 6.5  # puedes ajustar entre 6.0–8.0 según el rebote deseado

            if total_speed > MAX_SPEED:
                scale = MAX_SPEED / total_speed
                controller.x_velocity *= scale
                controller.velocity *= scale

    def separate_objects(sphere_pos, normal, penetration):
        """
        Separa los objetos que están penetrando
        """
        separation_distance = penetration + 1e-3  # Margen de seguridad
        sphere_pos += normal * separation_distance
        return sphere_pos

    def check_ground_contact(controller, sphere_pos):
        """
        Verifica si la esfera está en contacto con el suelo
        """
        ground_level = -box_height / 2 + 0.35  # Ajustar según el tamaño de la esfera
        
        if sphere_pos[1] <= ground_level:
            if controller.velocity <= 0:  # Solo si está cayendo o quieta
                sphere_pos[1] = ground_level
                
                # Si la velocidad es muy baja, detener completamente
                if abs(controller.velocity) < controller.min_bounce_threshold:
                    controller.velocity = 0
                    controller.jump = False
                    controller.on_ground = True
                    # Aplicar fricción del suelo
                    controller.x_velocity *= controller.ground_friction
                    
                    if abs(controller.x_velocity) < 0.2:
                        controller.x_velocity = 0.0

                else:
                    # Rebote en el suelo
                    controller.velocity = abs(controller.velocity) * controller.ground_restitution
                    controller.on_ground = False
                
                return True
        else:
            controller.on_ground = False
        
        return False

    # FUNCIÓN UPDATE PRINCIPAL MEJORADA
    def update(dt):
        controller.time += dt
        world.update()
        # axis.update()

        pos = world["esfera"]["position"].copy()

        # Movimiento horizontal SOLO si no está bloqueado
        if not controller.locked:
            controller.x_velocity = controller.direction[0] * controller.speed

        # Aplicar resistencia del aire
        if controller.jump:
            controller.x_velocity *= controller.air_resistance

        # Actualizar posición horizontal
        controller.x_pos += controller.x_velocity * dt
        pos[0] = controller.x_pos
        # Forzar la coordenada Z a 0 para evitar desplazamientos numéricos no deseados
        pos[2] = 0.0

        # Solo aplicar gravedad si se ha presionado espacio (es decir, si está en salto)
        if controller.jump:
            controller.velocity -= controller.gravity * dt
            pos[1] += controller.velocity * dt

        # Actualizar posición en el mundo
        world["esfera"]["position"] = pos.copy()
        manager.set_position("esfera", pos)

        # Verificar colisión con el suelo primero
        if check_ground_contact(controller, pos):
            world["esfera"]["position"] = pos.copy()
            manager.set_position("esfera", pos)

        # Verificar colisiones con otros objetos
        collisions = manager.check_collision("esfera")
        if collisions:
            for collision_name in collisions:
                if collision_name == "esfera":
                    continue
                
                # Obtener información del obstáculo
                if collision_name not in world:
                    continue
                    
                obstacle_pos = world[collision_name]["position"]
                
                # Obtener colliders
                sphere_collider = None
                obstacle_collider = None
                
                for collider in manager.colliders:
                    if collider.name == "esfera":
                        sphere_collider = collider
                    elif collider.name == collision_name:
                        obstacle_collider = collider
                
                if not sphere_collider or not obstacle_collider:
                    continue
                
                # Calcular información de colisión (ACTUALIZADO con impacto y distancia del centro)
                normal, penetration, collision_type, impact_point, distance_from_center = get_collision_info(
                    pos, obstacle_pos,
                    [sphere_collider.minSize, sphere_collider.maxSize],
                    [obstacle_collider.minSize, obstacle_collider.maxSize]
                )
                
                # Separar objetos
                pos = separate_objects(pos, normal, penetration)
                controller.x_pos = pos[0]
                
                # Aplicar respuesta de colisión (ACTUALIZADO con deflexión basada en posición)
                apply_collision_response(controller, normal, collision_type, collision_name, impact_point, distance_from_center)
                
                # Actualizar posición después de la colisión
                world["esfera"]["position"] = pos.copy()
                manager.set_position("esfera", pos)
                
                # Solo una colisión por frame para estabilidad
                break

        # Límites del tablero con rebote
        margin = 0.48
        if pos[0] < -box_width/2 + margin:
            pos[0] = -box_width/2 + margin
            controller.x_pos = pos[0]
            controller.x_velocity = abs(controller.x_velocity) * controller.wall_restitution
        elif pos[0] > box_width/2 - margin:
            pos[0] = box_width/2 - margin
            controller.x_pos = pos[0]
            controller.x_velocity = -abs(controller.x_velocity) * controller.wall_restitution
        
        # Cancelar movimiento lateral si es muy pequeño cerca de los bordes
        if abs(controller.x_velocity) < 0.2:
            if abs(pos[0] - (-box_width/2 + margin)) < 1e-2 or abs(pos[0] - (box_width/2 - margin)) < 1e-2:
                controller.x_velocity = 0.0

        # Asegurar actualización final
        world["esfera"]["position"] = pos.copy()
        manager.set_position("esfera", pos)



    clock.schedule_interval(update, 1 / 60)
    run()