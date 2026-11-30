extends CharacterBody2D

const VELOCIDAD = 200.0
const SALTO = -350.0
var gravedad = ProjectSettings.get_setting("physics/2d/default_gravity")

func _physics_process(delta):
	velocity.y += gravedad * delta
	var direccion = Input.get_axis("ui_left", "ui_right")
	velocity.x = direccion * VELOCIDAD
	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = SALTO
	move_and_slide()
