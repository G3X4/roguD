import tcod
from tcod import libtcodpy
import numpy as np

SCREEN_WIDTH = 80
SCREEN_HEIGHT = 50

PANEL_HEIGHT = 5
PANEL_Y = SCREEN_HEIGHT - PANEL_HEIGHT

MAP_WIDTH = 80
MAP_HEIGHT = 45

FOV_RADIUS = 8
FOV_LIGHT_WALLS = True


class Entity:
    """Игрок, монстр или предмет."""
    def __init__(
        self,
        x,
        y,
        char,
        color,
        name="",
        blocks=False,
        hp=0,
        power=0,
        item=None,
    ):
        self.x = x
        self.y = y
        self.char = char
        self.color = color
        self.name = name
        self.blocks = blocks

        self.max_hp = hp
        self.hp = hp
        self.power = power

        self.item = item
        self.inventory = []

    def is_alive(self):
        return self.hp > 0


def create_map():
    game_map = np.zeros((MAP_HEIGHT, MAP_WIDTH), dtype=np.int8)

    game_map[0, :] = 1
    game_map[-1, :] = 1
    game_map[:, 0] = 1
    game_map[:, -1] = 1

    for _ in range(200):
        x = np.random.randint(1, MAP_WIDTH - 1)
        y = np.random.randint(1, MAP_HEIGHT - 1)
        game_map[y, x] = 1

    return game_map


def render(console, game_map, entities, fov, explored, player, message_log):
    console.clear()

    for x in range(MAP_WIDTH):
        for y in range(MAP_HEIGHT):
            visible = fov[y, x]

            if visible:
                explored[y, x] = True
                if game_map[y, x] == 1:
                    console.print(x, y, "#", fg=(200, 200, 200))
                else:
                    console.print(x, y, ".", fg=(120, 120, 120))

            elif explored[y, x]:
                if game_map[y, x] == 1:
                    console.print(x, y, "#", fg=(60, 60, 60))
                else:
                    console.print(x, y, ".", fg=(40, 40, 40))

    for entity in entities:
        if fov[entity.y, entity.x]:
            console.print(entity.x, entity.y, entity.char, fg=entity.color)

    for x in range(SCREEN_WIDTH):
        console.print(x, PANEL_Y, "-", fg=(80, 80, 80))

    console.print(1, PANEL_Y + 1,
                  f"HP: {player.hp}/{player.max_hp}",
                  fg=(255, 50, 50))

    for i, msg in enumerate(message_log):
        console.print(1, PANEL_Y + 2 + i, msg[:SCREEN_WIDTH - 2])


def spawn_enemies(game_map, player, max_enemies=5):
    enemies = []

    enemy_types = [
        {"char": "g", "color": (255, 0, 0), "hp": 6, "power": 2},
        {"char": "o", "color": (0, 128, 0), "hp": 10, "power": 3},
        {"char": "T", "color": (128, 0, 128), "hp": 15, "power": 4},
    ]

    attempts = 0
    while len(enemies) < max_enemies and attempts < 100:
        x = np.random.randint(1, game_map.shape[1] - 1)
        y = np.random.randint(1, game_map.shape[0] - 1)
        attempts += 1

        if (
            game_map[y, x] == 0
            and (x, y) != (player.x, player.y)
            and not any(e.blocks and e.x == x and e.y == y for e in enemies)
        ):
            etype = np.random.choice(enemy_types)
            enemy = Entity(
                x, y,
                etype["char"],
                etype["color"],
                name="Monster",
                blocks=True,
                hp=etype["hp"],
                power=etype["power"],
            )
            enemies.append(enemy)

    return enemies


def player_move_or_attack(dx, dy, player, game_map, entities, message_log):
    nx = player.x + dx
    ny = player.y + dy

    for entity in entities:
        if entity.blocks and entity.x == nx and entity.y == ny:
            entity.hp -= player.power
            add_message(message_log,
                        f"You hit {entity.char} ({entity.hp} HP)")
            if not entity.is_alive():
                add_message(message_log, f"{entity.char} dies.")
                entities.remove(entity)
            return True

    if game_map[ny, nx] == 0:
        player.x = nx
        player.y = ny
        return True

    return False


def pickup_item(player, entities, message_log):
    for entity in entities[:]:
        if entity.item and entity.x == player.x and entity.y == player.y:
            player.inventory.append(entity)
            entities.remove(entity)
            add_message(message_log,
                        f"Picked up: {entity.name}")
            return True

    add_message(message_log, "Nothing here.")
    return False


def handle_keys(event, player, game_map, entities, message_log):
    dx = dy = 0

    if event.sym == tcod.event.KeySym.UP:
        dy = -1
    elif event.sym == tcod.event.KeySym.DOWN:
        dy = 1
    elif event.sym == tcod.event.KeySym.LEFT:
        dx = -1
    elif event.sym == tcod.event.KeySym.RIGHT:
        dx = 1
    elif event.sym == tcod.event.KeySym.G:
        return pickup_item(player, entities, message_log)

    if dx != 0 or dy != 0:
        return player_move_or_attack(
            dx, dy, player, game_map, entities, message_log
        )

    return False


def enemy_take_turn(entity, player, game_map, entities, message_log):
    dx = player.x - entity.x
    dy = player.y - entity.y
    distance = max(abs(dx), abs(dy))

    if distance <= 1:
        player.hp -= entity.power
        add_message(message_log,
                    f"{entity.char} hits you ({player.hp} HP)")
        if not player.is_alive():
            add_message(message_log, "You died.")
            raise SystemExit()

    else:
        step_x = 1 if dx > 0 else -1 if dx < 0 else 0
        step_y = 1 if dy > 0 else -1 if dy < 0 else 0

        target_x = entity.x + step_x
        target_y = entity.y + step_y

        if (
            game_map[target_y, target_x] == 0
            and not any(
                e.blocks and e.x == target_x and e.y == target_y
                for e in entities
            )
        ):
            entity.x = target_x
            entity.y = target_y


def add_message(log, text, limit=5):
    log.append(text)
    if len(log) > limit:
        log.pop(0)


def main():
    tileset = tcod.tileset.load_tilesheet(
        "Cheepicus_8x8x2.png",
        16, 16,
        tcod.tileset.CHARMAP_CP437
    )

    with tcod.context.new(
        columns=SCREEN_WIDTH,
        rows=SCREEN_HEIGHT,
        tileset=tileset,
        title="Roguelike Prototype",
        vsync=True
    ) as context:

        console = tcod.console.Console(
            SCREEN_WIDTH, SCREEN_HEIGHT
        )

        game_map = create_map()

        player = Entity(
            40, 25,
            "@",
            (255, 255, 255),
            name="Player",
            blocks=True,
            hp=20,
            power=5
        )

        enemies = spawn_enemies(game_map, player, max_enemies=8)
        entities = [player] + enemies

        potion = Entity(
            15, 10,
            "!",
            (255, 0, 255),
            name="Healing Potion",
            item={"heal": 5}
        )
        entities.append(potion)

        transparent = game_map == 0
        explored = np.zeros((MAP_HEIGHT, MAP_WIDTH), dtype=bool)

        message_log = []

        while True:
            fov = tcod.map.compute_fov(
                transparent,
                (player.y, player.x),
                radius=FOV_RADIUS,
                light_walls=FOV_LIGHT_WALLS,
                algorithm=libtcodpy.FOV_BASIC
            )

            render(console, game_map, entities,
                   fov, explored, player, message_log)

            context.present(console)

            for event in tcod.event.wait():
                if event.type == "QUIT":
                    raise SystemExit()

                if event.type == "KEYDOWN":
                    acted = handle_keys(
                        event, player, game_map,
                        entities, message_log
                    )

                    if acted:
                        for entity in entities[:]:
                            if entity is not player:
                                enemy_take_turn(
                                    entity,
                                    player,
                                    game_map,
                                    entities,
                                    message_log
                                )


if __name__ == "__main__":
    main()