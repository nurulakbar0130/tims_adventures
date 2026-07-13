import pygame
import sys
import os
import math
import random
import xml.etree.ElementTree as ET

# Initialize Pygame
pygame.init()
pygame.mixer.init()

# Game Constants
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
FPS = 60

# Paths Setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESOURCES_DIR = os.path.join(BASE_DIR, "Resources")

def load_tsx(tsx_path):
    """
    Parses a TSX tileset XML file and returns a dictionary of local_id -> pygame.Surface.
    Handles both sheet-based tilesets and individual-image tilesets.
    """
    tree = ET.parse(tsx_path)
    root = tree.getroot()
    
    tilewidth = int(root.attrib['tilewidth'])
    tileheight = int(root.attrib['tileheight'])
    
    tiles = {}
    tsx_dir = os.path.dirname(tsx_path)
    
    # Case 1: Single image sheet
    img_elem = root.find('image')
    if img_elem is not None:
        source = img_elem.attrib['source']
        img_full_path = os.path.normpath(os.path.join(tsx_dir, source))
        try:
            sheet = pygame.image.load(img_full_path).convert_alpha()
        except pygame.error as e:
            print(f"Error loading sheet image {img_full_path}: {e}")
            return {}
            
        columns = int(root.attrib.get('columns', 1))
        tilecount = int(root.attrib.get('tilecount', 0))
        for tile_id in range(tilecount):
            row = tile_id // columns
            col = tile_id % columns
            x = col * tilewidth
            y = row * tileheight
            # Avoid out of bounds subsurfaces if the sheet is smaller
            if x + tilewidth <= sheet.get_width() and y + tileheight <= sheet.get_height():
                sub_surf = sheet.subsurface(pygame.Rect(x, y, tilewidth, tileheight))
                tiles[tile_id] = sub_surf
    else:
        # Case 2: Individual images per tile
        for tile_elem in root.findall('tile'):
            tile_id = int(tile_elem.attrib['id'])
            tile_img_elem = tile_elem.find('image')
            if tile_img_elem is not None:
                source = tile_img_elem.attrib['source']
                img_full_path = os.path.normpath(os.path.join(tsx_dir, source))
                try:
                    img = pygame.image.load(img_full_path).convert_alpha()
                    tiles[tile_id] = img
                except pygame.error as e:
                    print(f"Error loading tile image {img_full_path}: {e}")
                    
    return tiles

def load_tmx(tmx_path):
    """
    Parses a TMX level XML file and returns a dictionary with map information,
    tile surfaces (dict of gid -> surface), layers list, and objectgroups.
    """
    tree = ET.parse(tmx_path)
    root = tree.getroot()
    
    map_width = int(root.attrib['width'])
    map_height = int(root.attrib['height'])
    tilewidth = int(root.attrib['tilewidth'])
    tileheight = int(root.attrib['tileheight'])
    
    tile_images = {} # gid -> pygame.Surface
    tmx_dir = os.path.dirname(tmx_path)
    
    # Load all tilesets
    for ts_elem in root.findall('tileset'):
        firstgid = int(ts_elem.attrib['firstgid'])
        source = ts_elem.attrib['source']
        
        # Resolve tileset path relative to TMX
        tsx_full_path = os.path.normpath(os.path.join(tmx_dir, source))
        tiles = load_tsx(tsx_full_path)
        for tile_id, img in tiles.items():
            gid = firstgid + tile_id
            tile_images[gid] = img
            
    # Load all tile layers in drawing order
    layers = []
    for layer_elem in root.findall('layer'):
        name = layer_elem.attrib['name']
        data_elem = layer_elem.find('data')
        
        # We only support CSV encoding
        if data_elem is not None and data_elem.attrib.get('encoding') == 'csv':
            csv_text = data_elem.text.strip()
            data = [int(x) for x in csv_text.replace('\n', '').split(',') if x.strip()]
            
            # Layer properties (visible, opacity, etc.)
            visible = int(layer_elem.attrib.get('visible', '1')) == 1
            
            layers.append({
                'name': name,
                'data': data,
                'width': int(layer_elem.attrib.get('width', map_width)),
                'height': int(layer_elem.attrib.get('height', map_height)),
                'visible': visible
            })
            
    # Load all objectgroups
    objectgroups = {}
    for og_elem in root.findall('objectgroup'):
        og_name = og_elem.attrib['name']
        objects = []
        for obj_elem in og_elem.findall('object'):
            obj_id = int(obj_elem.attrib['id'])
            x = float(obj_elem.attrib['x'])
            y = float(obj_elem.attrib['y'])
            width = float(obj_elem.attrib.get('width', 0))
            height = float(obj_elem.attrib.get('height', 0))
            name = obj_elem.attrib.get('name', '')
            
            # Check for polygon points (used for slopes)
            poly_elem = obj_elem.find('polygon')
            polygon = None
            if poly_elem is not None:
                pts_str = poly_elem.attrib['points']
                polygon = []
                for pt in pts_str.split(' '):
                    px, py = map(float, pt.split(','))
                    polygon.append((px, py))
                    
            # Check for point
            is_point = obj_elem.find('point') is not None
            
            objects.append({
                'id': obj_id,
                'name': name,
                'x': x,
                'y': y,
                'width': width,
                'height': height,
                'polygon': polygon,
                'point': is_point
            })
        objectgroups[og_name] = objects
        
    return {
        'width': map_width,
        'height': map_height,
        'tilewidth': tilewidth,
        'tileheight': tileheight,
        'tile_images': tile_images,
        'layers': layers,
        'objectgroups': objectgroups
    }

# Load Fonts
FONT_REGULAR = os.path.join(RESOURCES_DIR, "font", "libre-franklin.regular.otf")
FONT_EXTRABOLD = os.path.join(RESOURCES_DIR, "font", "libre-franklin.extrabold.otf")

def get_font(path, size):
    try:
        return pygame.font.Font(path, size)
    except:
        return pygame.font.SysFont("Arial", size)

# Load SFX safely
def load_sfx(filename):
    path = os.path.join(RESOURCES_DIR, "music", filename)
    if os.path.exists(path):
        try:
            return pygame.mixer.Sound(path)
        except Exception as e:
            print(f"Error loading sound {filename}: {e}")
    return None

SFX_COIN = load_sfx("Retro PickUp Coin 04.wav")
SFX_JUMP = load_sfx("jump.wav")
SFX_STOMP = load_sfx("Sound_1.wav")
SFX_HIT = load_sfx("Sound_2.wav")
SFX_CLICK = load_sfx("klick1.wav")
SFX_VICTORY = load_sfx("victory.wav")
SFX_SHOOT = load_sfx("zipclick.wav")

if SFX_COIN: SFX_COIN.set_volume(0.5)
if SFX_JUMP: SFX_JUMP.set_volume(0.4)
if SFX_STOMP: SFX_STOMP.set_volume(0.6)
if SFX_HIT: SFX_HIT.set_volume(0.6)
if SFX_CLICK: SFX_CLICK.set_volume(0.4)
if SFX_VICTORY: SFX_VICTORY.set_volume(0.5)
if SFX_SHOOT: SFX_SHOOT.set_volume(0.4)

# Load Music safely
def play_bg_music():
    path = os.path.join(RESOURCES_DIR, "music", "Road to Dazir.ogg")
    if os.path.exists(path):
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.3)
            pygame.mixer.music.play(-1)
        except Exception as e:
            print(f"Error playing music: {e}")

# Particles
class Particle:
    def __init__(self, x, y, color, size, vx, vy, life):
        self.x = x
        self.y = y
        self.color = color
        self.size = size
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1
        
    def draw(self, surf, offset_x, offset_y):
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        p_surf = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
        pygame.draw.circle(p_surf, (*self.color, alpha), (self.size, self.size), self.size)
        surf.blit(p_surf, (int(self.x - self.size - offset_x), int(self.y - self.size - offset_y)))

# Camera
class Camera:
    def __init__(self, width, height):
        self.rect = pygame.Rect(0, 0, width, height)
        self.width = width
        self.height = height
        self.shake_amount = 0
        self.shake_timer = 0
        
    def apply(self, entity):
        if isinstance(entity, pygame.Rect):
            return entity.move(-self.rect.x, -self.rect.y)
        return pygame.Rect(entity.x - self.rect.x, entity.y - self.rect.y, entity.width, entity.height)
        
    def shake(self, amount, duration):
        self.shake_amount = amount
        self.shake_timer = duration
        
    def update(self, target_rect, map_w_px, map_h_px):
        # Target position
        x = target_rect.centerx - int(self.width / 2)
        y = target_rect.centery - int(self.height / 2)
        
        # Smooth interpolation (lerp)
        self.rect.x += int((x - self.rect.x) * 0.1)
        self.rect.y += int((y - self.rect.y) * 0.1)
        
        # Clamp camera to map bounds
        self.rect.x = max(0, min(self.rect.x, map_w_px - self.width))
        self.rect.y = max(0, min(self.rect.y, map_h_px - self.height))
        
        # Apply screen shake if active
        if self.shake_timer > 0:
            self.rect.x += random.randint(-self.shake_amount, self.shake_amount)
            self.rect.y += random.randint(-self.shake_amount, self.shake_amount)
            self.shake_timer -= 1

# Player Class
class Player(pygame.Rect):
    def __init__(self, x, y):
        # Collision rect size is slightly smaller than sprite for better feel
        super().__init__(x, y, 24, 44)
        self.px = float(x)
        self.py = float(y)
        
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.climbing = False
        self.wall_sliding = False
        self.invincible_timer = 0
        self.health = 3
        self.max_health = 3
        self.coins = 0
        self.shoot_cooldown = 0
        
        self.speed = 4.0
        self.run_multiplier = 1.6
        self.gravity = 0.5
        self.jump_force = -11.0
        self.climb_speed = 3.0
        
        self.direction = "right"
        self.state = "idle"  # idle, run, jump, fall, climb, wall_slide
        
        # Load Animation sheets
        self.anims = {}
        self.anim_frame = 0.0
        self.load_animations()
        
    def load_animations(self):
        char_dir = os.path.join(RESOURCES_DIR, "images", "Jungle Asset Pack", "character_edited")
        
        # Format: (filename, frame_width, frame_height)
        anim_data = {
            "idle": ("idle outline big.png", 32, 53),
            "run": ("run outline big.png", 36, 53),
            "jump": ("jump outline big.png", 28, 53),
            "fall": ("mid air outline.png", 32, 54),
            "climb": ("climb outline big.png", 32, 54),
            "ledge_grab": ("ledge grab outline big.png", 32, 61)
        }
        
        for name, (file, fw, fh) in anim_data.items():
            path = os.path.join(char_dir, file)
            if os.path.exists(path):
                sheet = pygame.image.load(path).convert_alpha()
                w, h = sheet.get_size()
                num_frames = w // fw
                frames_right = []
                frames_left = []
                for i in range(num_frames):
                    # For run outline, ignore 9th frame if it is out of bounds
                    if i * fw + fw <= w:
                        rect = pygame.Rect(i * fw, 0, fw, h)
                        frame = sheet.subsurface(rect)
                        # Pad frame to 32 wide if it is smaller (like jump which is 28)
                        if fw < 32:
                            padded = pygame.Surface((32, h), pygame.SRCALPHA)
                            padded.blit(frame, ((32 - fw) // 2, 0))
                            frame = padded
                        frames_right.append(frame)
                        frames_left.append(pygame.transform.flip(frame, True, False))
                self.anims[name] = {"right": frames_right, "left": frames_left}
            else:
                # Fallback empty surface
                fallback = pygame.Surface((32, 48), pygame.SRCALPHA)
                pygame.draw.rect(fallback, (0, 200, 100), (0, 0, 32, 48))
                self.anims[name] = {"right": [fallback], "left": [fallback]}

    def update_state(self):
        if self.climbing:
            self.state = "climb"
        elif self.wall_sliding:
            self.state = "ledge_grab" # Map wall slide to ledge grab animation
        elif not self.on_ground:
            if self.vy < 0:
                self.state = "jump"
            else:
                self.state = "fall"
        elif abs(self.vx) > 0.1:
            self.state = "run"
        else:
            self.state = "idle"

    def animate(self):
        self.update_state()
        frames = self.anims[self.state][self.direction]
        
        # Determine animation speed
        speed_factor = 0.15
        if self.state == "run":
            speed_factor = 0.25 * (abs(self.vx) / self.speed)
        elif self.state == "climb":
            # Only animate when moving vertically
            speed_factor = 0.15 if abs(self.vy) > 0 else 0.0
            
        self.anim_frame = (self.anim_frame + speed_factor) % len(frames)
        return frames[int(self.anim_frame)]

    def draw(self, screen, camera):
        sprite = self.animate()
        
        # Flash if invincible
        if self.invincible_timer > 0 and (self.invincible_timer // 4) % 2 == 0:
            return
            
        # Draw sprite aligned to the bottom center of the collision rect
        draw_x = self.x - (sprite.get_width() - self.width) // 2
        draw_y = self.y + self.height - sprite.get_height()
        
        screen.blit(sprite, (draw_x - camera.rect.x, draw_y - camera.rect.y))

# Enemy Class (Angry Pig)
class AngryPig(pygame.Rect):
    def __init__(self, x, y):
        super().__init__(x, y, 32, 28)
        self.px = float(x)
        self.py = float(y)
        self.vx = -1.5
        self.vy = 0.0
        self.direction = "left"
        self.on_ground = False
        self.is_dead = False
        self.death_timer = 0
        
        self.anims = {}
        self.anim_frame = 0.0
        self.load_animations()
        
    def load_animations(self):
        pig_dir = os.path.join(RESOURCES_DIR, "images", "Pixel Adventure", "enemies", "AngryPig")
        
        anim_data = {
            "walk": ("Walk (36x30) pink.png", 36, 30, 16),
            "idle": ("Idle (36x30) pink.png", 36, 30, 9),
            "die": ("Die (36x30).png", 36, 30, 7) # Actually 7 frames in a row
        }
        
        for name, (file, fw, fh, count) in anim_data.items():
            path = os.path.join(pig_dir, file)
            if os.path.exists(path):
                sheet = pygame.image.load(path).convert_alpha()
                frames_right = []
                frames_left = []
                # Die sheet is 252x90, containing 7 frames per row. Row 0 is standard pink.
                for i in range(count):
                    rect = pygame.Rect(i * fw, 0, fw, fh)
                    frame = sheet.subsurface(rect)
                    # Scale to 32x28
                    scaled = pygame.transform.scale(frame, (36, 30))
                    frames_left.append(scaled)
                    frames_right.append(pygame.transform.flip(scaled, True, False))
                self.anims[name] = {"right": frames_right, "left": frames_left}
            else:
                # Fallback block
                fallback = pygame.Surface((32, 28), pygame.SRCALPHA)
                pygame.draw.rect(fallback, (255, 100, 100), (0, 0, 32, 28))
                self.anims[name] = {"right": [fallback], "left": [fallback]}
                
    def update(self, solid_blocks, map_w_px):
        if self.is_dead:
            self.death_timer += 1
            return
            
        # Gravity
        self.vy += 0.5
        self.py += self.vy
        self.y = int(self.py)
        
        # Vertical collision
        self.on_ground = False
        for block in solid_blocks:
            if self.colliderect(block):
                if self.vy > 0:
                    self.bottom = block.top
                    self.py = float(self.y)
                    self.vy = 0
                    self.on_ground = True
                elif self.vy < 0:
                    self.top = block.bottom
                    self.py = float(self.y)
                    self.vy = 0
                    
        # Horizontal patrol movement
        self.px += self.vx
        self.x = int(self.px)
        
        # Turn around on walls
        turn = False
        for block in solid_blocks:
            if self.colliderect(block):
                if self.vx > 0:
                    self.right = block.left
                    self.px = float(self.x)
                    turn = True
                elif self.vx < 0:
                    self.left = block.right
                    self.px = float(self.x)
                    turn = True
                    
        # Turn around near map boundaries
        if self.left < 0:
            self.left = 0
            self.px = 0.0
            turn = True
        elif self.right > map_w_px:
            self.right = map_w_px
            self.px = float(map_w_px - self.width)
            turn = True
            
        # Optional: Turn around before falling off platform edges
        if self.on_ground:
            # Check edge ahead
            check_offset = 16 if self.vx > 0 else -16
            check_rect = pygame.Rect(self.centerx + check_offset - 8, self.bottom + 2, 16, 8)
            has_ground_ahead = False
            for block in solid_blocks:
                if check_rect.colliderect(block):
                    has_ground_ahead = True
                    break
            if not has_ground_ahead:
                turn = True
                
        if turn:
            self.vx = -self.vx
            self.direction = "right" if self.vx > 0 else "left"

    def animate(self):
        state = "die" if self.is_dead else "walk"
        frames = self.anims[state][self.direction]
        
        if self.is_dead:
            self.anim_frame = min(len(frames) - 1, self.death_timer // 6)
        else:
            self.anim_frame = (self.anim_frame + 0.15) % len(frames)
            
        return frames[int(self.anim_frame)]

    def draw(self, screen, camera):
        sprite = self.animate()
        draw_x = self.x - (sprite.get_width() - self.width) // 2
        draw_y = self.y + self.height - sprite.get_height()
        screen.blit(sprite, (draw_x - camera.rect.x, draw_y - camera.rect.y))

# Coin Class
class Coin(pygame.Rect):
    def __init__(self, x, y, coin_type):
        super().__init__(x, y, 16, 16)
        self.coin_type = coin_type # 0: Gold (3 pts), 1: Silver (2 pts), 2: Copper (1 pt)
        self.anim_frame = random.randint(0, 7) # Random offset to desynchronize spin
        
        # Slices from coins_animation.png
        self.frames = []
        self.load_frames()
        
    def load_frames(self):
        path = os.path.join(RESOURCES_DIR, "images", "coins_animation.png")
        if os.path.exists(path):
            sheet = pygame.image.load(path).convert_alpha()
            # 3 rows of 8 frames of 16x16
            row_y = self.coin_type * 16
            for col in range(8):
                rect = pygame.Rect(col * 16, row_y, 16, 16)
                self.frames.append(sheet.subsurface(rect))
        else:
            # Fallback color squares
            fallback = pygame.Surface((16, 16), pygame.SRCALPHA)
            color = (255, 215, 0) if self.coin_type == 0 else (192, 192, 192) if self.coin_type == 1 else (205, 127, 50)
            pygame.draw.circle(fallback, color, (8, 8), 8)
            self.frames = [fallback] * 8
            
    def update(self):
        self.anim_frame = (self.anim_frame + 0.15) % len(self.frames)
        
    def draw(self, screen, camera):
        sprite = self.frames[int(self.anim_frame)]
        screen.blit(sprite, (self.x - camera.rect.x, self.y - camera.rect.y))

# Parallax background scrolling helper
class ParallaxBackground:
    def __init__(self):
        bg_dir = os.path.join(RESOURCES_DIR, "images", "Parallax Forest Background (Seamless)", "edited")
        
        # Load layers (08 is deepest sky, 07 is midground, 06 is foreground forest)
        self.layers = []
        layer_files = ["08_Forest.png", "07_Forest.png", "06_Forest.png"]
        # Scroll speeds (x_ratio, y_ratio)
        self.ratios = [(0.05, 0.02), (0.15, 0.05), (0.35, 0.10)]
        
        for f in layer_files:
            path = os.path.join(bg_dir, f)
            if os.path.exists(path):
                img = pygame.image.load(path).convert_alpha()
                # Scale background vertically to fit map height or screen height, maintaining seamless width
                # Let's scale it to fit 960 width by 640 height to cover the screen area
                img = pygame.transform.scale(img, (960, 640))
                self.layers.append(img)
            else:
                self.layers.append(None)
                
    def draw(self, screen, camera):
        screen.fill((14, 22, 28)) # Dark background color fallback
        
        for i, img in enumerate(self.layers):
            if img is None:
                continue
                
            rx, ry = self.ratios[i]
            # Horizontal infinite scrolling
            bg_w = img.get_width()
            offset_x = int(-camera.rect.x * rx) % bg_w
            
            # Vertical parallax adjustment (stay anchored to screen bottom)
            offset_y = int(-camera.rect.y * ry)
            
            # Blit twice horizontally for seamless wrap
            screen.blit(img, (offset_x - bg_w, offset_y))
            screen.blit(img, (offset_x, offset_y))

# Bullet Class
class Bullet(pygame.Rect):
    def __init__(self, x, y, direction, img):
        super().__init__(x, y, 16, 12)
        self.px = float(x)
        self.py = float(y)
        self.vx = 10.0 if direction == "right" else -10.0
        self.image = img
        
    def update(self):
        self.px += self.vx
        self.x = int(self.px)

# Game Class
class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Jungle Adventure Platformer")
        
        # Set app icon
        icon_path = os.path.join(RESOURCES_DIR, "tim_icon.ico")
        if os.path.exists(icon_path):
            try:
                icon = pygame.image.load(icon_path)
                pygame.display.set_icon(icon)
            except:
                pass
                
        self.clock = pygame.time.Clock()
        self.current_level = 0
        self.max_levels = 3
        self.score = 0
        self.state = "playing"
        
        # Load bullet image
        bullet_path = os.path.join(RESOURCES_DIR, "images", "bullet.png")
        if os.path.exists(bullet_path):
            self.bullet_img = pygame.image.load(bullet_path).convert_alpha()
            self.bullet_img = pygame.transform.scale(self.bullet_img, (16, 12))
        else:
            self.bullet_img = pygame.Surface((16, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(self.bullet_img, (255, 255, 0), (0, 0, 16, 12))
            
        self.player_bullets = []
        
        # Load HUD heart
        heart_path = os.path.join(RESOURCES_DIR, "images", "HUD", "heart.png")
        if os.path.exists(heart_path):
            self.heart_img = pygame.image.load(heart_path).convert_alpha()
            self.heart_img = pygame.transform.scale(self.heart_img, (32, 32))
        else:
            self.heart_img = pygame.Surface((32, 32), pygame.SRCALPHA)
            pygame.draw.polygon(self.heart_img, (255, 0, 0), [(16, 30), (2, 12), (7, 4), (16, 10), (25, 4), (30, 12)])
            

            
        self.parallax_bg = ParallaxBackground()
        
        # Transition variables
        self.fade_alpha = 0
        self.fade_target_state = None
        self.fade_target_level = None
        
        # Level setup
        self.map_data = None
        self.camera = None
        self.player = None
        self.solid_blocks = []
        self.oneway_platforms = []
        self.ladders = []
        self.slopes = []
        self.spikes = []
        self.coins_list = []
        self.enemies = []
        self.particles = []
        self.help_texts = [] # tuples of (surface, rect)
        self.goal_rect = None
        self.victory_timer = 0
        
        play_bg_music()
        self.load_level(0)
        
    def load_level(self, lvl_idx):
        self.current_level = lvl_idx
        path = os.path.join(RESOURCES_DIR, "levels", f"level{lvl_idx}.tmx")
        if not os.path.exists(path):
            print(f"Level file {path} not found!")
            pygame.quit()
            sys.exit()
            
        # Clear old lists
        self.solid_blocks.clear()
        self.oneway_platforms.clear()
        self.ladders.clear()
        self.slopes.clear()
        self.spikes.clear()
        self.coins_list.clear()
        self.enemies.clear()
        self.particles.clear()
        self.help_texts.clear()
        self.victory_timer = 0
        self.player_bullets.clear()
        
        # Load map
        self.map_data = load_tmx(path)
        
        # Setup camera
        self.camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)
        
        # Parse Object Groups
        spawn_pos = (100, 100)
        
        for og_name, objs in self.map_data['objectgroups'].items():
            for obj in objs:
                rect = pygame.Rect(obj['x'], obj['y'], obj['width'], obj['height'])
                
                if obj['name'] == 'spawn' or (og_name == 'markers' and obj['name'] == 'spawn'):
                    spawn_pos = (obj['x'], obj['y'] - 32)
                elif obj['name'] == 'goal':
                    self.goal_rect = rect
                elif obj['name'] == 'ladder':
                    self.ladders.append(rect)
                elif obj['name'] == 'oneway':
                    self.oneway_platforms.append(rect)
                elif obj['name'] == 'spikes':
                    self.spikes.append(rect)
                elif obj['name'] == 'coin':
                    coin_type = obj['id'] % 3 # Gold, Silver, Bronze
                    self.coins_list.append(Coin(obj['x'], obj['y'], coin_type))
                elif obj['name'] == 'mob_spawn':
                    self.enemies.append(AngryPig(obj['x'], obj['y'] - 2))
                elif obj['name'] == 'slope':
                    # Parse slope points
                    if obj['polygon'] is not None:
                        # Find left-most and right-most absolute vertices
                        abs_pts = [(obj['x'] + px, obj['y'] + py) for px, py in obj['polygon']]
                        abs_pts.sort(key=lambda p: p[0]) # sort by X
                        self.slopes.append({
                            'left_x': abs_pts[0][0],
                            'left_y': abs_pts[0][1],
                            'right_x': abs_pts[-1][0],
                            'right_y': abs_pts[-1][1],
                            'rect': rect
                        })
                else:
                    # Solid blocks (obstacles with no specific name or general obstacles)
                    if og_name in ['ground', 'obstacles', 'Object Layer 2']:
                        self.solid_blocks.append(rect)
                        
        # Initialize Player at spawn position
        self.player = Player(*spawn_pos)
        self.player.coins = self.score
        
        # Load help texts overlaid on screen
        # Help texts are tiles in layer 2 or help_text TSX tiles. We can check where they are placed in layer data.
        # But we can also look at the 'help_texts' tileset (firstgid=85/70/...).
        # To make it simple, we check any tile layer after layer 1 for tiles, and draw them.
        # Since we load tile_images, let's pre-cache layer 2 draws as static lists!
        self.layer_drawables = []
        for layer in self.map_data['layers']:
            # We skip 'ground' layers or main layers when rendering layers individually
            draw_list = []
            w = layer['width']
            h = layer['height']
            tw = self.map_data['tilewidth']
            th = self.map_data['tileheight']
            
            for idx, gid in enumerate(layer['data']):
                if gid == 0:
                    continue
                row = idx // w
                col = idx % w
                
                # Tiled aligns tall tiles to the bottom of the grid cell
                img = self.map_data['tile_images'].get(gid)
                if img:
                    img_h = img.get_height()
                    tx = col * tw
                    ty = row * th + th - img_h
                    draw_list.append((img, pygame.Rect(tx, ty, img.get_width(), img_h)))
            self.layer_drawables.append((layer['name'], draw_list))
            
    def respawn_player(self):
        # Find spawn position from map data
        spawn_pos = (100, 100)
        for og_name, objs in self.map_data['objectgroups'].items():
            for obj in objs:
                if obj['name'] == 'spawn' or (og_name == 'markers' and obj['name'] == 'spawn'):
                    spawn_pos = (obj['x'], obj['y'] - 32)
                    break
        self.player.px = float(spawn_pos[0])
        self.player.py = float(spawn_pos[1])
        self.player.x = int(self.player.px)
        self.player.y = int(self.player.py)
        self.player.vx = 0
        self.player.vy = 0
        self.player.climbing = False
        self.player.wall_sliding = False
        self.player.invincible_timer = 90
        self.player_bullets.clear()
        
    def trigger_fade(self, state, level=None):
        self.fade_target_state = state
        self.fade_target_level = level
        
    def handle_transitions(self):
        # Fade in / out logic
        if self.fade_target_state is not None:
            # Fade out
            self.fade_alpha += 10
            if self.fade_alpha >= 255:
                self.fade_alpha = 255
                self.state = self.fade_target_state
                if self.fade_target_level is not None:
                    self.load_level(self.fade_target_level)
                elif self.fade_target_state == "respawn":
                    self.respawn_player()
                    self.state = "playing"
                self.fade_target_state = None
                self.fade_target_level = None
        else:
            # Fade in
            if self.fade_alpha > 0:
                self.fade_alpha -= 10
                if self.fade_alpha < 0:
                    self.fade_alpha = 0

    def draw_fade_screen(self):
        if self.fade_alpha > 0:
            fade_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            fade_surf.fill((0, 0, 0))
            fade_surf.set_alpha(self.fade_alpha)
            self.screen.blit(fade_surf, (0, 0))

    def update_player_physics(self):
        p = self.player
        if p.invincible_timer > 0:
            p.invincible_timer -= 1
            
        if self.victory_timer > 0:
            # Player is static during victory celebration
            p.vx = 0
            p.vy = 0
            return
            
        keys = pygame.key.get_pressed()
        
        # Check ladder overlap
        on_ladder = False
        ladder_rect = None
        for r in self.ladders:
            if r.colliderect(p):
                on_ladder = True
                ladder_rect = r
                break
                
        if not on_ladder:
            p.climbing = False
            
        # Shoot cooldown decrement
        if p.shoot_cooldown > 0:
            p.shoot_cooldown -= 1
            
        # Check shooting input (X, J, Left Ctrl, or Left Mouse Button)
        shoot_press = keys[pygame.K_x] or keys[pygame.K_j] or keys[pygame.K_LCTRL] or pygame.mouse.get_pressed()[0]
        if shoot_press and p.shoot_cooldown == 0:
            p.shoot_cooldown = 15 # 15 frames delay (~0.25s)
            # Spawn bullet in player facing direction
            bx = p.right if p.direction == "right" else p.left - 16
            by = p.centery - 6
            self.player_bullets.append(Bullet(bx, by, p.direction, self.bullet_img))
            if SFX_SHOOT:
                SFX_SHOOT.play()

        # Input controls
        move_left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        move_right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        move_up = keys[pygame.K_UP] or keys[pygame.K_w]
        move_down = keys[pygame.K_DOWN] or keys[pygame.K_s]
        jump_press = keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]
        run_press = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        
        # Determine movement speed
        current_speed = p.speed
        if run_press and p.on_ground:
            current_speed *= p.run_multiplier
            
        # Vertical movement (Climbing)
        if on_ladder:
            if move_up:
                p.climbing = True
                p.vy = -p.climb_speed
                # Center player horizontally on ladder
                p.px += (ladder_rect.centerx - p.centerx) * 0.2
                p.x = int(p.px)
            elif move_down:
                p.climbing = True
                p.vy = p.climb_speed
                p.px += (ladder_rect.centerx - p.centerx) * 0.2
                p.x = int(p.px)
            elif p.climbing:
                p.vy = 0.0 # Stay suspended
                
        if p.climbing:
            # Apply climb vertical movement
            p.py += p.vy
            p.y = int(p.py)
            
            # Jump out of climbing
            if jump_press:
                p.climbing = False
                p.vy = p.jump_force
                if SFX_JUMP: SFX_JUMP.play()
                
            # Horizontal controls while climbing (slower)
            if move_left:
                p.px -= p.speed * 0.5
                p.direction = "left"
            elif move_right:
                p.px += p.speed * 0.5
                p.direction = "right"
                
            p.x = int(p.px)
            # Basic map horizontal boundary check
            p.x = max(0, min(p.x, self.map_data['width'] * 32 - p.width))
            p.px = float(p.x)
            
            # Check bottom exit
            if p.on_ground and move_down:
                p.climbing = False
        else:
            # Standard Horizontal Movement
            if move_left:
                p.vx = -current_speed
                p.direction = "left"
                # Run particles
                if p.on_ground and random.random() < 0.2:
                    self.particles.append(Particle(p.right, p.bottom, (220, 200, 150), 3, random.uniform(0.5, 2.0), random.uniform(-1.0, -0.2), 20))
            elif move_right:
                p.vx = current_speed
                p.direction = "right"
                if p.on_ground and random.random() < 0.2:
                    self.particles.append(Particle(p.left, p.bottom, (220, 200, 150), 3, random.uniform(-2.0, -0.5), random.uniform(-1.0, -0.2), 20))
            else:
                p.vx = 0.0
                
            # Wall sliding and Wall Jumping
            is_touching_wall = False
            wall_dir = 0 # -1 left, 1 right
            
            # Fake check wall offset
            check_wall_left = pygame.Rect(p.x - 3, p.y + 4, 3, p.height - 8)
            check_wall_right = pygame.Rect(p.right, p.y + 4, 3, p.height - 8)
            
            for block in self.solid_blocks:
                if check_wall_left.colliderect(block):
                    is_touching_wall = True
                    wall_dir = -1
                    break
                elif check_wall_right.colliderect(block):
                    is_touching_wall = True
                    wall_dir = 1
                    break
                    
            p.wall_sliding = False
            if is_touching_wall and not p.on_ground and p.vy > 0:
                # Sliding down
                if (wall_dir == -1 and move_left) or (wall_dir == 1 and move_right):
                    p.wall_sliding = True
                    p.vy = min(p.vy, 1.5) # Cap fall speed
                    
                    # Wall slide particles
                    if random.random() < 0.15:
                        px = p.left if wall_dir == -1 else p.right
                        self.particles.append(Particle(px, p.centery, (100, 80, 50), 2, random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), 15))
                        
            # Apply Gravity
            if p.on_ground:
                p.vy = 0.0
            else:
                if not p.wall_sliding:
                    p.vy += p.gravity
                else:
                    p.vy += p.gravity * 0.2
                
            # Jump
            if jump_press and p.on_ground:
                p.vy = p.jump_force
                p.on_ground = False
                if SFX_JUMP: SFX_JUMP.play()
                # Jump dust
                for _ in range(8):
                    self.particles.append(Particle(p.centerx, p.bottom, (220, 210, 180), 4, random.uniform(-2, 2), random.uniform(-3, -0.5), 25))
            elif jump_press and p.wall_sliding:
                # Wall Jump! Push away from wall
                p.vy = p.jump_force * 0.95
                p.vx = -wall_dir * p.speed * 1.3
                p.px = float(p.x + p.vx)
                p.wall_sliding = False
                p.direction = "right" if wall_dir == -1 else "left"
                if SFX_JUMP: SFX_JUMP.play()
                for _ in range(6):
                    px = p.left if wall_dir == -1 else p.right
                    self.particles.append(Particle(px, p.centery, (150, 150, 150), 3, -wall_dir * random.uniform(1, 3), random.uniform(-2, 0), 20))
                    
            # Move X
            p.px += p.vx
            p.x = int(p.px)
            
            # Map boundary clamp X
            map_w = self.map_data['width'] * 32
            if p.left < 0:
                p.left = 0
                p.px = 0.0
                p.vx = 0
            elif p.right > map_w:
                p.right = map_w
                p.px = float(map_w - p.width)
                p.vx = 0
                
            # Horizontal Collisions
            for block in self.solid_blocks:
                if p.colliderect(block):
                    if p.vx > 0:
                        p.right = block.left
                        p.px = float(p.x)
                    elif p.vx < 0:
                        p.left = block.right
                        p.px = float(p.x)
                    p.vx = 0
                    
            # Move Y
            was_falling = p.vy > 0
            p.py += p.vy
            p.y = int(p.py)
            
            # Vertical Collisions with Solid Blocks
            p.on_ground = False
            for block in self.solid_blocks:
                if p.colliderect(block):
                    if p.vy > 0:
                        p.bottom = block.top
                        p.py = float(p.y)
                        p.vy = 0
                        p.on_ground = True
                        if was_falling:
                            # Land particles
                            for _ in range(4):
                                self.particles.append(Particle(p.centerx, p.bottom, (220, 200, 180), 3, random.uniform(-1.5, 1.5), random.uniform(-1.5, -0.5), 15))
                    elif p.vy < 0:
                        p.top = block.bottom
                        p.py = float(p.y)
                        p.vy = 0
                        
            # One-Way Platforms Collision
            if p.vy >= 0 and not move_down:
                for plat in self.oneway_platforms:
                    # Check if player was above platform bottom prior to movement
                    # and overlaps vertically
                    if p.colliderect(plat) and (p.bottom - p.vy <= plat.top + 8):
                        p.bottom = plat.top
                        p.py = float(p.y)
                        p.vy = 0
                        p.on_ground = True
                        if was_falling:
                            for _ in range(3):
                                self.particles.append(Particle(p.centerx, p.bottom, (200, 200, 200), 2, random.uniform(-1, 1), random.uniform(-1, -0.2), 12))
                                
            # Slope Collisions
            for slope in self.slopes:
                # Check if player is horizontally overlapping the slope bounds
                if p.centerx >= slope['left_x'] and p.centerx <= slope['right_x']:
                    # Calculate Y on slope top slanted line
                    t = (p.centerx - slope['left_x']) / (slope['right_x'] - slope['left_x'])
                    slope_y = slope['left_y'] + t * (slope['right_y'] - slope['left_y'])
                    
                    # If player's bottom intersects the slope vertically
                    if p.bottom >= slope_y - 8 and p.bottom <= slope_y + 16 and p.vy >= 0:
                        p.bottom = int(slope_y)
                        p.py = float(p.y)
                        p.vy = 0
                        p.on_ground = True
                        
            # Final ground check 1 pixel below player to maintain accurate on_ground state without Y jitter
            check_ground_rect = pygame.Rect(p.x, p.bottom, p.width, 1)
            still_on_ground = False
            for block in self.solid_blocks:
                if check_ground_rect.colliderect(block):
                    still_on_ground = True
                    break
            if not still_on_ground:
                for plat in self.oneway_platforms:
                    if check_ground_rect.colliderect(plat):
                        still_on_ground = True
                        break
            if not still_on_ground:
                for slope in self.slopes:
                    if p.centerx >= slope['left_x'] and p.centerx <= slope['right_x']:
                        t = (p.centerx - slope['left_x']) / (slope['right_x'] - slope['left_x'])
                        slope_y = slope['left_y'] + t * (slope['right_y'] - slope['left_y'])
                        if abs(p.bottom - slope_y) <= 4:
                            still_on_ground = True
                            break
            p.on_ground = still_on_ground
                        
        # Spikes / Death Check
        for spike in self.spikes:
            if p.colliderect(spike):
                self.take_damage()
                break
                
        # Fall off map death check
        map_h_px = self.map_data['height'] * 32
        if p.top > map_h_px + 64:
            self.take_damage()

    def take_damage(self):
        p = self.player
        if p.invincible_timer <= 0:
            p.health -= 1
            if SFX_HIT: SFX_HIT.play()
            self.camera.shake(6, 15)
            p.invincible_timer = 90 # 1.5 seconds invincibility
            
            # Particle splash
            for _ in range(12):
                self.particles.append(Particle(p.centerx, p.centery, (255, 50, 50), 4, random.uniform(-3, 3), random.uniform(-4, 0), 25))
                
            if p.health <= 0:
                self.score = 0
                self.trigger_fade("playing", 0)
            else:
                # Respawn at start position with fade keeping current health
                self.trigger_fade("respawn")

    def update_game_elements(self):
        # Update player bullets
        for bullet in self.player_bullets[:]:
            bullet.update()
            
            # Check collision with solid blocks
            hit_wall = False
            for block in self.solid_blocks:
                if bullet.colliderect(block):
                    hit_wall = True
                    break
            if hit_wall:
                if bullet in self.player_bullets:
                    self.player_bullets.remove(bullet)
                for _ in range(3):
                    self.particles.append(Particle(bullet.centerx, bullet.centery, (220, 220, 180), 2, random.uniform(-1, 1), random.uniform(-1, 1), 10))
                continue
                
            # Check collision with enemies
            hit_enemy = False
            for enemy in self.enemies:
                if not enemy.is_dead and bullet.colliderect(enemy):
                    enemy.is_dead = True
                    hit_enemy = True
                    if SFX_STOMP: SFX_STOMP.play()
                    
                    # Stomp/hit splash particles
                    for _ in range(8):
                        self.particles.append(Particle(enemy.centerx, enemy.centery, (255, 100, 100), 3, random.uniform(-2, 2), random.uniform(-2, 2), 15))
                    break
                    
            if hit_enemy:
                if bullet in self.player_bullets:
                    self.player_bullets.remove(bullet)
                continue
                
            # Remove if offscreen
            if not self.camera.rect.colliderect(bullet):
                if bullet in self.player_bullets:
                    self.player_bullets.remove(bullet)

        # Update coins
        p = self.player
        for coin in self.coins_list[:]:
            coin.update()
            if p.colliderect(coin):
                # Worth Gold (3), Silver (2), Copper (1)
                pts = 3 if coin.coin_type == 0 else 2 if coin.coin_type == 1 else 1
                p.coins += pts
                self.score = p.coins
                self.coins_list.remove(coin)
                if SFX_COIN: SFX_COIN.play()
                
                # Sparkle particles
                for _ in range(5):
                    self.particles.append(Particle(coin.centerx, coin.centery, (255, 230, 100) if coin.coin_type == 0 else (210, 210, 255), 2, random.uniform(-1, 1), random.uniform(-1, 1), 15))
                    
        # Update enemies
        map_w_px = self.map_data['width'] * 32
        for enemy in self.enemies[:]:
            enemy.update(self.solid_blocks, map_w_px)
            
            if enemy.is_dead:
                # Disappear after animation finishes
                if enemy.death_timer > 40:
                    self.enemies.remove(enemy)
                continue
                
            # Stomp check
            if p.colliderect(enemy):
                # If player is falling and player's feet are above enemy's head
                if p.vy > 0 and p.bottom <= enemy.top + 16:
                    enemy.is_dead = True
                    p.vy = -8.0 # Bounce
                    p.on_ground = False
                    if SFX_STOMP: SFX_STOMP.play()
                    
                    # Stomp splash particles
                    for _ in range(10):
                        self.particles.append(Particle(enemy.centerx, enemy.top, (255, 180, 200), 3, random.uniform(-2, 2), random.uniform(-2, 0), 20))
                else:
                    # Enemy hits player
                    self.take_damage()
                    
        # Goal check
        if self.goal_rect and p.colliderect(self.goal_rect):
            if self.victory_timer == 0:
                self.victory_timer = 1
                if SFX_VICTORY: SFX_VICTORY.play()
                
        # Victory counter
        if self.victory_timer > 0:
            self.victory_timer += 1
            # Sparkles around player
            if random.random() < 0.3:
                self.particles.append(Particle(p.centerx + random.randint(-16, 16), p.y + random.randint(0, 40), (100, 255, 150), 3, 0, -random.uniform(0.5, 1.5), 20))
            if self.victory_timer > 120: # 2 seconds victory pause
                self.victory_timer = 0
                next_lvl = self.current_level + 1
                if next_lvl < self.max_levels:
                    self.trigger_fade("playing", next_lvl)
                else:
                    self.trigger_fade("victory")

        # Update particles
        for p_obj in self.particles[:]:
            p_obj.update()
            if p_obj.life <= 0:
                self.particles.remove(p_obj)
                
        # Camera update
        map_h_px = self.map_data['height'] * 32
        self.camera.update(p, map_w_px, map_h_px)

    def draw_hud(self):
        # Draw Lives (Hearts)
        for i in range(self.player.max_health):
            # If heart is active
            if i < self.player.health:
                self.screen.blit(self.heart_img, (15 + i * 36, 15))
            else:
                # Dead heart outline/gray
                dead_heart = self.heart_img.copy()
                dead_heart.fill((50, 50, 50, 150), special_flags=pygame.BLEND_RGBA_MULT)
                self.screen.blit(dead_heart, (15 + i * 36, 15))
                
        # Draw Coin Count
        font = get_font(FONT_EXTRABOLD, 24)
        coin_lbl = font.render(f"COINS: {self.player.coins}", True, (255, 230, 70))
        # Drop shadow
        coin_lbl_shadow = font.render(f"COINS: {self.player.coins}", True, (30, 30, 20))
        self.screen.blit(coin_lbl_shadow, (15 + 2, 55 + 2))
        self.screen.blit(coin_lbl, (15, 55))
        
        # Draw level label
        level_lbl = font.render(f"LEVEL {self.current_level}", True, (255, 255, 255))
        self.screen.blit(level_lbl, (SCREEN_WIDTH - level_lbl.get_width() - 20, 15))

    def draw_play_screen(self):
        # 1. Draw Parallax Background
        self.parallax_bg.draw(self.screen, self.camera)
        
        # 2. Draw static layer tiles in order (Layer 1 first, then Layer 2)
        # Layer 1 is 'ground' or 'Tile Layer 1'
        # Layer 2 is decoration
        for layer_name, draw_list in self.layer_drawables:
            for img, rect in draw_list:
                # Frustum culling: check if tile is visible in camera
                if camera_rect := camera_intersect(rect, self.camera.rect):
                    # Blit relative to camera
                    self.screen.blit(img, (rect.x - self.camera.rect.x, rect.y - self.camera.rect.y))
                    
        # 3. Draw Coins
        for coin in self.coins_list:
            if self.camera.rect.colliderect(coin):
                coin.draw(self.screen, self.camera)
                
        # 4. Draw Enemies
        for enemy in self.enemies:
            if self.camera.rect.colliderect(enemy):
                enemy.draw(self.screen, self.camera)
                
        # Draw Player Bullets
        for bullet in self.player_bullets:
            if self.camera.rect.colliderect(bullet):
                self.screen.blit(bullet.image, (bullet.x - self.camera.rect.x, bullet.y - self.camera.rect.y))
                
        # 5. Draw Player
        self.player.draw(self.screen, self.camera)
        
        # 6. Draw Particles
        for p_obj in self.particles:
            p_obj.draw(self.screen, self.camera.rect.x, self.camera.rect.y)
            
        # 7. HUD overlay
        self.draw_hud()

    def draw_menu_parallax(self, ticks):
        # Automatically scroll camera in main menu for aesthetics
        dummy_camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)
        dummy_camera.rect.x = int((math.sin(ticks * 0.002) + 1.0) * 0.5 * 500)
        dummy_camera.rect.y = 100
        self.parallax_bg.draw(self.screen, dummy_camera)



    def draw_game_over(self, mouse_pos, clicks):
        # Draw playing screen frozen under overlay
        self.draw_play_screen()
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((30, 10, 10, 180))
        self.screen.blit(overlay, (0, 0))
        
        font = get_font(FONT_EXTRABOLD, 64)
        title = font.render("GAME OVER", True, (255, 80, 80))
        self.screen.blit(title, ((SCREEN_WIDTH - title.get_width()) // 2, 180))
        
        buttons = [
            ("Coba Lagi", "playing_start", 380),
            ("Keluar", "exit", 470)
        ]
        self.draw_menu_buttons(buttons, mouse_pos, clicks)

    def draw_victory(self, mouse_pos, clicks):
        self.draw_menu_parallax(pygame.time.get_ticks())
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((15, 30, 20, 200))
        self.screen.blit(overlay, (0, 0))
        
        font = get_font(FONT_EXTRABOLD, 64)
        title = font.render("VICTORY!", True, (100, 255, 100))
        self.screen.blit(title, ((SCREEN_WIDTH - title.get_width()) // 2, 120))
        
        # Display Final Score
        score_font = get_font(FONT_EXTRABOLD, 28)
        score_txt = score_font.render(f"Total Skor Koin Kemenangan: {self.score}", True, (255, 230, 70))
        self.screen.blit(score_txt, ((SCREEN_WIDTH - score_txt.get_width()) // 2, 230))
        
        congrats_font = get_font(FONT_REGULAR, 20)
        congrats = congrats_font.render("Selamat! Anda berhasil menyelamatkan hutan rimba!", True, (200, 240, 210))
        self.screen.blit(congrats, ((SCREEN_WIDTH - congrats.get_width()) // 2, 290))
        
        buttons = [
            ("Main Lagi", "playing_start", 400),
            ("Keluar", "exit", 490)
        ]
        self.draw_menu_buttons(buttons, mouse_pos, clicks)

    def draw_menu_buttons(self, buttons, mouse_pos, clicks):
        btn_font = get_font(FONT_EXTRABOLD, 24)
        
        for name, action, cy in buttons:
            btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 170, cy - 30, 340, 60)
            hover = btn_rect.collidepoint(mouse_pos)
            
            # Glow HSL-tailored premium colors
            bg_color = (25, 35, 55) if hover else (15, 20, 30)
            border_color = (100, 200, 255) if hover else (50, 70, 100)
            text_color = (255, 255, 255) if hover else (180, 190, 210)
            
            # Draw rounded rectangles
            pygame.draw.rect(self.screen, bg_color, btn_rect, border_radius=10)
            pygame.draw.rect(self.screen, border_color, btn_rect, width=2, border_radius=10)
            
            txt = btn_font.render(name, True, text_color)
            self.screen.blit(txt, (btn_rect.centerx - txt.get_width() // 2, btn_rect.centery - txt.get_height() // 2))
            
            if hover and clicks[0]:
                if SFX_CLICK: SFX_CLICK.play()
                if action == "exit":
                    pygame.quit()
                    sys.exit()
                elif action == "playing_start":
                    self.score = 0
                    self.trigger_fade("playing", 0)
                elif action == "retry":
                    self.score = 0 # reset score on game over retry
                    self.trigger_fade("playing", self.current_level)
                else:
                    self.trigger_fade(action)

    def run(self):
        while True:
            mouse_pos = pygame.mouse.get_pos()
            clicks = [False, False, False]
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1: # Left Click
                        clicks[0] = True
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                            
            # Process Game State Logic
            if self.state == "playing":
                self.update_player_physics()
                self.update_game_elements()
                self.draw_play_screen()
            elif self.state == "game_over":
                self.draw_game_over(mouse_pos, clicks)
            elif self.state == "victory":
                self.draw_victory(mouse_pos, clicks)
                
            # Handle Fade transitions
            self.handle_transitions()
            self.draw_fade_screen()
            
            pygame.display.flip()
            self.clock.tick(FPS)

# Helper function to check overlap inside camera view frustum
def camera_intersect(r1, r2):
    return r1.colliderect(r2)

if __name__ == '__main__':
    game = Game()
    game.run()
