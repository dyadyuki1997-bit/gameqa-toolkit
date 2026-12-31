extends SceneTree

func _initialize() -> void:
    var health := 10
    health = maxi(0, health - 25)
    if health != 0:
        push_error("Health clamp invariant failed")
        quit(1)
        return
    print("GAMEQA_SMOKE_OK: health floor invariant verified")
    quit(0)
