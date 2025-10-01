# [CC3501] Tarea 4: Lucky Ball

**Nombre:** Pablo Reyes Pomés  
**Sección:** 2  
**Fecha de Entrega:** 30-06-25  
**Profesor:** Valentín Muñoz Apablaza  
**Auxiliares:** Julieta Coloma, Catalina Gajardo

## Descripción

Este proyecto implementa una versión simplificada de un juego tipo Plinko en 3D. El jugador controla una esfera que cae y rebota a través de una serie de obstáculos dentro de una caja vertical cerrada, simulando una experiencia de juego de azar y física.

## Contenido

* Implementación de física de colisiones con rebotes realistas.

  * Restitución variable según el tipo de superficie (pared, suelo, obstáculo).

  * Deflexión angular del rebote basada en el punto de impacto.

* Tablero tridimensional cerrado:

  * Fondo con textura.

  * Paredes laterales, piso y techo con textura de madera.

* Obstáculos 3D distribuidos en una cuadrícula dentro del tablero.

  * Modelos alternados entre rocas y árboles.

  * Materiales con componentes difusa, especular y ambiental.

* Sistema de iluminación con luz direccional para la escena.

* Sistema de puntaje que recompensa las colisiones únicas con obstáculos.

* Mecanismo de detección de softlock (atasco) para reiniciar automáticamente la partida.

* Interfaz de usuario (UI) en pantalla que muestra el puntaje actual, el récord y mensajes contextuales de reinicio.

## Decisiones de diseño

* El juego está construido usando la librería `pyglet` para renderizado y manejo de eventos.

* Se utilizan shaders personalizados para manejar la iluminación y texturas de los modelos 3D.

* La gestión de la escena se realiza mediante un `SceneGraph` para organizar jerárquicamente los objetos.

* Para la detección y resolución de colisiones, se emplea un `CollisionManager` junto con `AABB` (Axis-Aligned Bounding Box) como colliders para la esfera y los obstáculos.

* Las funciones de física (`calculate_impact_point`, `calculate_distance_from_center`, `get_collision_info`, `apply_collision_response`, `separate_objects`, `check_ground_contact`) fueron diseñadas para simular rebotes realistas con deflexión angular y disipación de energía.

* Los modelos 3D y texturas están organizados en el directorio `/assets/`.

* La interfaz de usuario se implementa con `pyglet.text.Label` para mostrar información importante al jugador.

## Archivos requeridos

* `t4_lucky_ball.py` - Código principal del juego.

* `/assets/` - Carpeta con modelos 3D y texturas:

  * `sphere.obj`

  * `Rock_1_I_Color1.obj`

  * `Tree_1_A_Color1.obj`

  * `background_texture.jpg`

  * `wood_texture.png`

* `/utils/` - Código auxiliar para la aplicación:

  * `camera.py`

  * `scene_graph.py`

  * `drawables.py`

  * `helpers.py`

  * `shapes.py`

  * `colliders.py`

* `/shaders/` - Shaders GLSL personalizados:

  * `color_mesh_lit.vert`

  * `color_mesh_lit.frag`

  * `textured_mesh_lit.vert`

  * `textured_mesh_lit.frag`

## Ejecución

1.  **Requisitos:** Es necesario tener Python instalado. Luego, se deben instalar las librerías necesarias:

    ```bash
    pip install pyglet numpy
    ```

2.  **Ejecutar:** Navegar al directorio donde se encuentra el archivo `t4_lucky_ball.py` y ejecutar el siguiente comando:

    ```bash
    python t4_lucky_ball.py
    ```

3.  **Controles:**

    -   **Flechas izquierda y derecha:** Mover la esfera horizontalmente (antes de caer).

    -   **Barra de Espacio:** Inicia la caída de la esfera y también se usa para reiniciar la partida después de que la esfera se detenga o se detecte un atasco.

## Notas

* La esfera comienza en una posición elevada y requiere que el jugador presione la barra de espacio para iniciar su caída.

* El sistema de puntaje se basa en colisiones con obstáculos únicos, incentivando la interacción con diferentes elementos del tablero.

* Se implementa una detección de "softlock" (atasco) que notifica al jugador y permite reiniciar la partida si la esfera permanece inmóvil por un tiempo prolongado (y no ha tocado el piso aún).

* Las propiedades físicas como la gravedad, resistencia del aire y coeficientes de restitución son ajustables para modificar el comportamiento de la esfera.

¡Prueba tu suerte en el juego de la Lucky Ball🔵🎰!