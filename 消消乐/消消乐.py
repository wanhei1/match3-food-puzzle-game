# main.py
# 美食消消乐 (最终完美修复版)

import cocos
import pyglet
import random
import os
import logging
from cocos.director import director
from cocos.scene import Scene
from cocos.layer import Layer
from cocos.sprite import Sprite
from cocos.text import Label
from cocos.actions import *
from cocos.scenes.transitions import FadeTRTransition as FadeTR

# 设置日志记录
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ==============================================================================
# 1. 游戏常量 (Game Constants)
# ==============================================================================
# 窗口和棋盘设置
WINDOW_WIDTH, WINDOW_HEIGHT = 800, 680  # 游戏窗口尺寸
BOARD_ROWS, BOARD_COLS = 8, 8  # 棋盘行列数
TILE_SIZE = 64  # 单个方块的像素尺寸

# 游戏规则设置
INITIAL_MOVES = 50  # 初始步数
TARGET_SCORE = 1500  # 目标分数
FOOD_TYPES_COUNT = 6  # 美食种类数量

# 界面布局设置
UI_AREA_HEIGHT = 140  # UI区域高度
GAME_AREA_HEIGHT = WINDOW_HEIGHT - UI_AREA_HEIGHT  # 游戏区域高度
MAX_BOARD_HEIGHT = GAME_AREA_HEIGHT - 20  # 棋盘最大高度
FOOD_SCALE = MAX_BOARD_HEIGHT / (BOARD_ROWS * TILE_SIZE)  # 方块缩放比例

# 特效设置
VFX_SCALE = 4.0  # 特效缩放比例
SHAKE_AMPLITUDE, SHAKE_DURATION = 15, 0.3  # 震动幅度和持续时间

# 计分系统
SCORE_MAP = {3: 30, 4: 50, 5: 100}  # 消除不同数量方块的得分

# 字体设置
FONT_NAME = "PixelifySans-VariableFont_wght"  # 字体名称
FONT_FILE = "assets/fonts/PixelifySans-VariableFont_wght.ttf"  # 字体文件路径

# 美食图片资源映射
FOOD_IMAGES = {
    0: "assets/images/foods/shrimp.png",  # 虾
    1: "assets/images/foods/fish.png",  # 鱼
    2: "assets/images/foods/egg.png",  # 鸡蛋
    3: "assets/images/foods/meat.png",  # 肉
    4: "assets/images/foods/cheese.png",  # 奶酪
    5: "assets/images/foods/tomato.png",  # 番茄
}

# 动画时间设置
SWAP_DURATION = 0.2  # 方块交换动画时间
DROP_DURATION = 0.3  # 方块下落动画时间
REMOVE_DURATION = 0.1  # 方块消除动画时间
RESHUFFLE_DISPLAY_TIME = 2.0  # 重新排列提示显示时间


# ==============================================================================
# 2. 自定义动作：屏幕震动
# ==============================================================================
class Shake(Action):
    """
    自定义震动动作类，用于在消除匹配时产生震动效果
    继承自Cocos2d的Action类
    """

    def __init__(self, duration, amplitude):
        """
        初始化震动动作
        Args:
            duration: 震动持续时间（秒）
            amplitude: 震动幅度（像素）
        """
        super().__init__()
        self.duration, self.amplitude, self.original_pos = duration, amplitude, None

    def start(self):
        """动作开始时记录目标的原始位置"""
        self.original_pos = self.target.position

    def update(self, t):
        """
        每帧更新时调用，产生随机偏移的震动效果
        Args:
            t: 动作进度（0-1）
        """
        if t < 1.0:
            # 在原始位置基础上添加随机偏移
            self.target.position = (
                self.original_pos[0] + random.randint(-self.amplitude, self.amplitude),
                self.original_pos[1] + random.randint(-self.amplitude, self.amplitude),
            )

    def stop(self):
        """动作结束时恢复目标到原始位置"""
        if self.original_pos:
            self.target.position = self.original_pos


# ==============================================================================
# 3. 游戏棋盘逻辑 (Model)
# ==============================================================================
class GameBoard:
    """
    游戏棋盘的核心逻辑类，负责管理游戏数据和规则
    包含方块生成、匹配检测、重力下落等核心功能
    """

    def __init__(self):
        """初始化游戏棋盘"""
        self.rows, self.cols, self.grid = BOARD_ROWS, BOARD_COLS, []
        logger.info(f"初始化游戏棋盘: {self.rows}x{self.cols}")

    def _generate_tile_data(self):
        """
        生成单个方块的数据
        Returns:
            dict: 包含类型ID和特殊状态的字典
        """
        return {"type_id": random.randint(0, FOOD_TYPES_COUNT - 1), "is_special": False}

    def populate_initial_board(self):
        """
        填充初始棋盘，确保开始时没有现成的匹配
        使用循环直到生成一个没有初始匹配且有可行移动的棋盘
        """
        while True:
            # 生成随机棋盘
            self.grid = [
                [self._generate_tile_data() for _ in range(self.cols)]
                for _ in range(self.rows)
            ]
            # 移除所有初始匹配
            while self.find_match_groups():
                self.remove_matches_at_startup(self.find_match_groups())
            # 确保有可行的移动
            if self.check_for_possible_moves():
                logger.info("成功生成初始棋盘")
                return

    def remove_matches_at_startup(self, matches):
        """
        在游戏开始时移除匹配，通过改变方块类型而不是删除
        Args:
            matches: 匹配组的列表
        """
        for group in matches:
            for r, c in group:
                # 获取允许的类型（排除当前类型）
                allowed_types = list(range(FOOD_TYPES_COUNT))
                if self.grid[r][c] and self.grid[r][c]["type_id"] in allowed_types:
                    allowed_types.remove(self.grid[r][c]["type_id"])
                if not allowed_types:
                    allowed_types = list(range(FOOD_TYPES_COUNT))
                # 随机选择新类型
                self.grid[r][c]["type_id"] = random.choice(allowed_types)

    def find_match_groups(self):
        """
        查找棋盘上所有的匹配组（3个或更多相同方块连成线）
        Returns:
            list: 匹配组列表，每个组是位置坐标的列表
        """
        matches = set()
        # 检查水平方向的匹配（从左到右）
        for r in range(self.rows):
            for c in range(self.cols - 2):
                if (
                    self.grid[r][c]
                    and self.grid[r][c + 1]
                    and self.grid[r][c + 2]
                    and self.grid[r][c]["type_id"]
                    == self.grid[r][c + 1]["type_id"]
                    == self.grid[r][c + 2]["type_id"]
                ):
                    matches.add((r, c))
                    matches.add((r, c + 1))
                    matches.add((r, c + 2))

        # 检查垂直方向的匹配（从下到上）
        for c in range(self.cols):
            for r in range(self.rows - 2):
                if (
                    self.grid[r][c]
                    and self.grid[r + 1][c]
                    and self.grid[r + 2][c]
                    and self.grid[r][c]["type_id"]
                    == self.grid[r + 1][c]["type_id"]
                    == self.grid[r + 2][c]["type_id"]
                ):
                    matches.add((r, c))
                    matches.add((r + 1, c))
                    matches.add((r + 2, c))

        return self.group_matches(list(matches))

    def group_matches(self, matches):
        """
        将相邻的匹配位置组合成连续的匹配组
        Args:
            matches: 匹配位置的列表
        Returns:
            list: 分组后的匹配组列表
        """
        if not matches:
            return []

        groups, visited = [], set()
        for r_start, c_start in matches:
            if (r_start, c_start) in visited:
                continue

            # 使用广度优先搜索找到连续的匹配区域
            current_group = set()
            q = [(r_start, c_start)]
            visited.add((r_start, c_start))

            while q:
                r, c = q.pop(0)
                current_group.add((r, c))
                # 检查四个方向的相邻位置
                for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
                    nr, nc = r + dr, c + dc
                    if (nr, nc) in matches and (nr, nc) not in visited:
                        visited.add((nr, nc))
                        q.append((nr, nc))

            groups.append(list(current_group))
        return groups

    def check_for_possible_moves(self):
        """
        检查棋盘上是否还有可行的移动
        Returns:
            bool: True如果有可行移动，False如果没有
        """
        for r in range(self.rows):
            for c in range(self.cols):
                # 检查水平交换
                if c < self.cols - 1:
                    temp_grid = [row[:] for row in self.grid]
                    (r1, c1), (r2, c2) = (r, c), (r, c + 1)
                    temp_grid[r1][c1], temp_grid[r2][c2] = (
                        temp_grid[r2][c2],
                        temp_grid[r1][c1],
                    )
                    if self.find_match_groups_from_grid(temp_grid):
                        return True

                # 检查垂直交换
                if r < self.rows - 1:
                    temp_grid = [row[:] for row in self.grid]
                    (r1, c1), (r2, c2) = (r, c), (r + 1, c)
                    temp_grid[r1][c1], temp_grid[r2][c2] = (
                        temp_grid[r2][c2],
                        temp_grid[r1][c1],
                    )
                    if self.find_match_groups_from_grid(temp_grid):
                        return True
        return False

    def find_match_groups_from_grid(self, grid):
        """
        从给定的网格中查找匹配组（用于模拟交换后的结果）
        Args:
            grid: 要检查的网格
        Returns:
            list: 匹配组列表
        """
        board_copy = GameBoard()
        board_copy.grid = grid
        return board_copy.find_match_groups()

    def apply_gravity(self):
        """
        应用重力效果，让方块下落填补空缺
        Returns:
            list: 移动操作列表，包含(原位置, 新位置)的元组
        """
        moves = []
        for c in range(self.cols):
            # 收集每列中非空的方块
            non_empty_tiles = [
                (r, self.grid[r][c])
                for r in range(self.rows)
                if self.grid[r][c] is not None
            ]

            # 清空整列
            for r in range(self.rows):
                self.grid[r][c] = None

            # 重新排列方块，从底部开始
            for i, (old_r, tile_data) in enumerate(non_empty_tiles):
                new_r = i
                self.grid[new_r][c] = tile_data
                if old_r != new_r:
                    moves.append(((old_r, c), (new_r, c)))
        return moves

    def refill_board(self):
        """
        填充棋盘中的空位置，生成新的方块
        Returns:
            list: 新方块列表，包含(位置, 数据)的元组
        """
        new_tiles = []
        for r in range(self.rows):
            for c in range(self.cols):
                if self.grid[r][c] is None:
                    new_data = self._generate_tile_data()
                    self.grid[r][c] = new_data
                    new_tiles.append(((r, c), new_data))
        return new_tiles


# ==============================================================================
# 4. 美食精灵 (View)
# ==============================================================================
class FoodTile(Sprite):
    """
    美食方块的可视化类，继承自Cocos2d的Sprite
    负责显示美食图片和特殊动画效果
    """

    def __init__(self, data, row, col):
        """
        初始化美食方块
        Args:
            data: 方块数据字典，包含type_id和is_special
            row: 方块在棋盘中的行位置
            col: 方块在棋盘中的列位置
        """
        self.type_id = data["type_id"]
        super().__init__(FOOD_IMAGES[self.type_id])
        self.is_special, self.row, self.col, self.scale = (
            data["is_special"],
            row,
            col,
            FOOD_SCALE,
        )

    def add_special_animation(self):
        """
        为特殊方块添加脉冲动画效果
        特殊方块可以清除整行或整列
        """
        if self.is_special:
            return
        self.is_special = True
        # 添加缩放动画：放大->缩小，循环播放
        self.do(Repeat(ScaleTo(self.scale * 1.2, 0.5) + ScaleTo(self.scale, 0.5)))


# ==============================================================================
# 5. 主游戏场景 (Controller)
# ==============================================================================
class GameLayer(Layer):
    """
    主游戏层，负责处理游戏逻辑、用户输入和界面显示
    继承自Cocos2d的Layer类，实现MVC架构中的Controller
    """

    is_event_handler = True  # 启用事件处理

    def __init__(self):
        """初始化游戏层，设置游戏状态和创建界面元素"""
        super().__init__()

        # 游戏状态变量
        self.score = 0  # 当前分数
        self.moves_left = INITIAL_MOVES  # 剩余步数
        self.combo_count = 0  # 连击数
        self.is_board_locked = False  # 棋盘是否被锁定（防止连续点击）
        self.selected_tile_pos = None  # 当前选中的方块位置

        # 创建游戏核心组件
        self.board = GameBoard()  # 游戏棋盘逻辑
        self.effect_manager = EffectManager(self)  # 特效管理器

        # 初始化棋盘
        self.board.populate_initial_board()

        # 计算棋盘显示位置（居中显示）
        board_pixel_width = BOARD_COLS * TILE_SIZE * FOOD_SCALE
        board_pixel_height = BOARD_ROWS * TILE_SIZE * FOOD_SCALE
        self.board_offset_x = (WINDOW_WIDTH - board_pixel_width) / 2
        self.board_offset_y = (WINDOW_HEIGHT - UI_AREA_HEIGHT - board_pixel_height) / 2

        # 方块精灵数组（用于快速访问屏幕上的方块）
        self.tile_sprites = [
            [None for _ in range(BOARD_COLS)] for _ in range(BOARD_ROWS)
        ]

        # 创建界面元素
        self._create_ui()
        self._create_board_sprites()
        self._create_selection_effect()
        logger.info("游戏层初始化完成")

    def _create_ui(self):
        try:
            bg_sprite = Sprite("assets/images/background/background.jpg")
            scale_x, scale_y = (
                WINDOW_WIDTH / bg_sprite.width,
                WINDOW_HEIGHT / bg_sprite.height,
            )
            bg_sprite.scale = min(scale_x, scale_y)
            bg_sprite.position = (WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2)
            self.add(bg_sprite, z=-1)
        except Exception as e:
            logger.error(f"加载背景失败: {e}")
        try:
            panel = Sprite("assets/images/ui/panel.png")
            panel.position = (WINDOW_WIDTH / 2, WINDOW_HEIGHT - UI_AREA_HEIGHT / 2)
            self.add(panel, z=1)
        except Exception as e:
            logger.error(f"加载UI面板失败: {e}")
        self.score_label = Label(
            "", font_name=FONT_NAME, font_size=16, anchor_x="center", anchor_y="center"
        )
        self.score_label.position = (
            WINDOW_WIDTH / 2,
            WINDOW_HEIGHT - UI_AREA_HEIGHT / 2 + 15,
        )
        self.add(self.score_label, z=2)
        self.moves_label = Label(
            "", font_name=FONT_NAME, font_size=16, anchor_x="center", anchor_y="center"
        )
        self.moves_label.position = (
            WINDOW_WIDTH / 2,
            WINDOW_HEIGHT - UI_AREA_HEIGHT / 2 - 15,
        )
        self.add(self.moves_label, z=2)
        self.combo_label = Label(
            "",
            font_name=FONT_NAME,
            font_size=14,
            color=(255, 255, 0, 255),
            anchor_x="center",
            anchor_y="center",
        )
        self.combo_label.position = (
            WINDOW_WIDTH / 2,
            WINDOW_HEIGHT - UI_AREA_HEIGHT / 2 - 65,
        )
        self.add(self.combo_label, z=2)
        self.update_ui()
        target_label = Label(
            f"Target: {TARGET_SCORE}",
            font_name=FONT_NAME,
            font_size=12,
            color=(200, 200, 200, 255),
            anchor_x="center",
            anchor_y="center",
        )
        target_label.position = (
            WINDOW_WIDTH / 2,
            WINDOW_HEIGHT - UI_AREA_HEIGHT / 2 - 40,
        )
        self.add(target_label, z=2)

    def _create_board_sprites(self):
        for r in range(BOARD_ROWS):
            for c in range(BOARD_COLS):
                self._create_tile_sprite(r, c)

    def _create_tile_sprite(self, r, c, start_offscreen=False):
        data = self.board.grid[r][c]
        if not data:
            return None
        sprite = FoodTile(data, r, c)
        target_pos = self._grid_to_pixel(r, c)
        if start_offscreen:
            sprite.position = (target_pos[0], WINDOW_HEIGHT + 100)
        else:
            sprite.position = target_pos
        self.tile_sprites[r][c] = sprite
        self.add(sprite, z=0)
        return sprite

    def _create_selection_effect(self):
        try:
            self.selection_box = Sprite("assets/images/vfx/selection_box.png")
            self.selection_box.visible = False
            self.selection_box.scale = FOOD_SCALE
            self.add(self.selection_box, z=5)
        except Exception as e:
            logger.error(f"加载选择框失败: {e}")
            self.selection_box = None

    def _grid_to_pixel(self, r, c):
        pixel_size = TILE_SIZE * FOOD_SCALE
        return (
            c * pixel_size + self.board_offset_x + pixel_size / 2,
            r * pixel_size + self.board_offset_y + pixel_size / 2,
        )

    def _pixel_to_grid(self, x, y):
        pixel_size = TILE_SIZE * FOOD_SCALE
        board_width, board_height = BOARD_COLS * pixel_size, BOARD_ROWS * pixel_size
        if not (
            self.board_offset_x < x < self.board_offset_x + board_width
            and self.board_offset_y < y < self.board_offset_y + board_height
        ):
            return None
        grid_r, grid_c = (
            int((y - self.board_offset_y) / pixel_size),
            int((x - self.board_offset_x) / pixel_size),
        )
        if 0 <= grid_r < BOARD_ROWS and 0 <= grid_c < BOARD_COLS:
            return (grid_r, grid_c)
        return None

    def on_mouse_press(self, x, y, buttons, modifiers):
        """
        处理鼠标点击事件
        实现方块选择和交换逻辑
        Args:
            x, y: 鼠标点击位置
            buttons: 鼠标按键
            modifiers: 修饰键状态
        """
        # 如果棋盘被锁定（动画进行中），忽略点击
        if self.is_board_locked:
            return

        # 将屏幕坐标转换为网格坐标
        pos = self._pixel_to_grid(x, y)
        if not pos:
            return

        if not self.selected_tile_pos:
            # 第一次点击：选择方块
            self.selected_tile_pos = pos
            if self.selection_box:
                self.selection_box.position = self._grid_to_pixel(*pos)
                self.selection_box.visible = True
        else:
            # 第二次点击：检查是否为相邻方块并交换
            if (
                abs(pos[0] - self.selected_tile_pos[0])
                + abs(pos[1] - self.selected_tile_pos[1])
                == 1
            ):
                self._handle_swap(self.selected_tile_pos, pos)
            # 取消选择
            self.selected_tile_pos = None
            if self.selection_box:
                self.selection_box.visible = False

    def _handle_swap(self, pos1, pos2):
        self.is_board_locked = True
        self.moves_left -= 1
        self.update_ui()
        self.combo_count = 0

        s1, s2 = (
            self.tile_sprites[pos1[0]][pos1[1]],
            self.tile_sprites[pos2[0]][pos2[1]],
        )
        if not s1 or not s2:
            self.end_turn()
            return

        s1.do(MoveTo(self._grid_to_pixel(*pos2), SWAP_DURATION))
        s2.do(MoveTo(self._grid_to_pixel(*pos1), SWAP_DURATION))

        temp_grid = [row[:] for row in self.board.grid]
        (r1, c1), (r2, c2) = pos1, pos2
        temp_grid[r1][c1], temp_grid[r2][c2] = temp_grid[r2][c2], temp_grid[r1][c1]

        if self.board.find_match_groups_from_grid(temp_grid):
            self.do(
                Delay(SWAP_DURATION) + CallFunc(self.process_valid_swap, pos1, pos2)
            )
        else:
            self.do(
                Delay(SWAP_DURATION) + CallFunc(self.process_invalid_swap, pos1, pos2)
            )

    def process_valid_swap(self, pos1, pos2):
        (r1, c1), (r2, c2) = pos1, pos2
        self.board.grid[r1][c1], self.board.grid[r2][c2] = (
            self.board.grid[r2][c2],
            self.board.grid[r1][c1],
        )
        s1, s2 = self.tile_sprites[r1][c1], self.tile_sprites[r2][c2]
        s1.row, s2.row, s1.col, s2.col = s2.row, s1.row, s2.col, s1.col
        self.tile_sprites[r1][c1], self.tile_sprites[r2][c2] = s2, s1
        self.check_board_state(action_pos=pos1)

    def process_invalid_swap(self, pos1, pos2):
        s1, s2 = (
            self.tile_sprites[pos1[0]][pos1[1]],
            self.tile_sprites[pos2[0]][pos2[1]],
        )
        s1.do(MoveTo(self._grid_to_pixel(*pos1), SWAP_DURATION))
        s2.do(MoveTo(self._grid_to_pixel(*pos2), SWAP_DURATION))
        self.do(Delay(SWAP_DURATION) + CallFunc(self.end_turn))

    def check_board_state(self, action_pos=None):
        self.is_board_locked = True
        match_groups = self.board.find_match_groups()

        if not match_groups:
            self.end_turn()
            return

        self.combo_count += 1
        self.update_ui()
        self.do(Shake(SHAKE_DURATION, SHAKE_AMPLITUDE))

        tiles_to_remove, special_tiles_created_at, total_score_this_turn = (
            set(),
            set(),
            0,
        )

        for group in match_groups:
            score = SCORE_MAP.get(len(group), 100) * self.combo_count
            total_score_this_turn += score
            self.effect_manager.create_score_popup(
                self._grid_to_pixel(group[0][0], group[0][1]), score
            )
            if len(group) >= 4 and action_pos:
                creation_pos = (
                    action_pos if action_pos in group else group[len(group) // 2]
                )
                if self.board.grid[creation_pos[0]][creation_pos[1]]:
                    self.board.grid[creation_pos[0]][creation_pos[1]]["is_special"] = (
                        True
                    )
                    special_tiles_created_at.add(creation_pos)
                    self.tile_sprites[creation_pos[0]][
                        creation_pos[1]
                    ].add_special_animation()
            for r, c in group:
                if (
                    self.board.grid[r][c]
                    and self.board.grid[r][c]["is_special"]
                    and (r, c) not in special_tiles_created_at
                ):
                    for i in range(BOARD_COLS):
                        tiles_to_remove.add((r, i))
                    for i in range(BOARD_ROWS):
                        tiles_to_remove.add((i, c))
            for pos in group:
                tiles_to_remove.add(pos)

        self.score += total_score_this_turn
        tiles_to_remove -= special_tiles_created_at
        self.update_ui()

        max_remove_delay = 0
        for r, c in tiles_to_remove:
            sprite = self.tile_sprites[r][c]
            if sprite:
                sprite.do(ScaleTo(0, REMOVE_DURATION) + Hide() + CallFunc(sprite.kill))
                self.effect_manager.create_explosion(sprite.position)
                self.board.grid[r][c] = None
                self.tile_sprites[r][c] = None
                max_remove_delay = max(max_remove_delay, REMOVE_DURATION)

        self.do(Delay(max_remove_delay) + CallFunc(self.process_gravity_and_refill))

    def process_gravity_and_refill(self):
        max_drop_delay = 0
        moves = self.board.apply_gravity()

        temp_sprite_map = {}
        for r in range(BOARD_ROWS):
            for c in range(BOARD_COLS):
                if self.tile_sprites[r][c]:
                    temp_sprite_map[(r, c)] = self.tile_sprites[r][c]

        for (old_r, old_c), (new_r, new_c) in moves:
            sprite_to_move = temp_sprite_map.get((old_r, old_c))
            if sprite_to_move:
                sprite_to_move.row, sprite_to_move.col = new_r, new_c
                self.tile_sprites[new_r][new_c] = sprite_to_move
                self.tile_sprites[old_r][old_c] = None
                anim = MoveTo(self._grid_to_pixel(new_r, new_c), DROP_DURATION)
                sprite_to_move.do(anim)
                max_drop_delay = max(max_drop_delay, DROP_DURATION)

        new_tiles_data = self.board.refill_board()
        for (r, c), data in new_tiles_data:
            sprite = self._create_tile_sprite(r, c, start_offscreen=True)
            anim = Delay(0.1) + MoveTo(self._grid_to_pixel(r, c), DROP_DURATION)
            sprite.do(anim)
            max_drop_delay = max(max_drop_delay, 0.1 + DROP_DURATION)

        if max_drop_delay > 0:
            self.do(Delay(max_drop_delay) + CallFunc(self.check_board_state))
        else:
            self.check_board_state()

    def end_turn(self):
        if not self.board.check_for_possible_moves():
            self.reshuffle_board()
        else:
            self.is_board_locked = False
            self._check_game_over()

    def reshuffle_board(self):
        logger.info("没有可行的移动，正在重排棋盘...")
        self.is_board_locked = True
        reshuffle_label = Label(
            "No more moves... Reshuffling!",
            font_name=FONT_NAME,
            font_size=20,
            anchor_x="center",
            anchor_y="center",
            color=(255, 255, 100, 255),
        )
        reshuffle_label.position = (WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2)
        self.add(reshuffle_label, z=20)

        def do_the_shuffle():
            reshuffle_label.kill()
            for r in range(BOARD_ROWS):
                for c in range(BOARD_COLS):
                    if self.tile_sprites[r][c]:
                        self.tile_sprites[r][c].kill()
            self.board.populate_initial_board()
            self._create_board_sprites()
            self.end_turn()

        self.do(Delay(RESHUFFLE_DISPLAY_TIME) + CallFunc(do_the_shuffle))

    def update_ui(self):
        if hasattr(self, "score_label") and self.score_label.element:
            self.score_label.element.text = f"Score: {self.score}"
        if hasattr(self, "moves_label") and self.moves_label.element:
            self.moves_label.element.text = f"Moves: {self.moves_left}"
        if hasattr(self, "combo_label") and self.combo_label.element:
            if self.combo_count > 1:
                self.combo_label.element.text = f"Combo x{self.combo_count}!"
            else:
                self.combo_label.element.text = ""

    def _check_game_over(self):
        if self.is_board_locked:
            return
        if self.score >= TARGET_SCORE:
            self.is_board_locked = True
            director.replace(FadeTR(create_end_scene(True), 1))
        elif self.moves_left <= 0:
            self.is_board_locked = True
            director.replace(FadeTR(create_end_scene(False), 1))


# ==============================================================================
# 6. 特效管理器
# ==============================================================================
class EffectManager:
    """
    特效管理器，负责创建和管理游戏中的视觉特效
    包括爆炸动画、分数弹出等效果
    """

    def __init__(self, game_layer):
        """
        初始化特效管理器
        Args:
            game_layer: 游戏层实例，用于添加特效精灵
        """
        self.game_layer = game_layer
        self.active_effects = []

        # 加载爆炸动画资源
        try:
            explosion_sheet = pyglet.image.load("assets/images/vfx/explosion.png")
            explosion_grid = pyglet.image.ImageGrid(explosion_sheet, 5, 5)
            self.explosion_anim = pyglet.image.Animation.from_image_sequence(
                explosion_grid, duration=0.04, loop=False
            )
        except Exception as e:
            logger.error(f"加载爆炸动画失败: {e}")
            self.explosion_anim = None

    def create_explosion(self, position):
        """
        在指定位置创建爆炸特效
        Args:
            position: 爆炸位置 (x, y)
        """
        if not self.explosion_anim:
            return

        vfx = Sprite(self.explosion_anim, position=position, scale=VFX_SCALE)
        self.game_layer.add(vfx, z=10)
        # 动画播放完毕后自动删除
        vfx.do(Delay(self.explosion_anim.get_duration()) + CallFunc(vfx.kill))

    def create_score_popup(self, position, score):
        """
        创建分数弹出特效
        Args:
            position: 弹出位置 (x, y)
            score: 要显示的分数
        """
        score_label = Label(
            f"+{score}",
            font_name=FONT_NAME,
            font_size=20,
            anchor_x="center",
            anchor_y="center",
            color=(255, 255, 0, 255),
        )
        score_label.position = position
        self.game_layer.add(score_label, z=15)

        # 向上移动并淡出
        score_label.do(
            (MoveBy((0, 50), 1.0) | FadeOut(1.0)) + CallFunc(score_label.kill)
        )


# ==============================================================================
# 7. 场景创建函数和程序入口
# ==============================================================================
def create_game_scene():
    """
    创建主游戏场景
    Returns:
        Scene: 包含游戏层的场景对象
    """
    scene = Scene()
    scene.add(GameLayer(), z=0)
    return scene


def create_end_scene(is_win):
    """
    创建游戏结束场景（胜利或失败）
    Args:
        is_win: 是否胜利
    Returns:
        Scene: 结束场景对象
    """
    end_scene = Scene()
    image_path = "assets/images/ui/win.png" if is_win else "assets/images/ui/lose.png"
    end_layer = Layer()

    # 加载结束画面图片
    try:
        end_sprite = Sprite(image_path)
        end_sprite.position = (WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2)
        end_layer.add(end_sprite)
    except Exception as e:
        logger.error(f"加载结束场景图片失败: {e}")

    # 添加重新开始提示
    label = Label(
        "Click to Restart",
        font_name=FONT_NAME,
        font_size=20,
        anchor_x="center",
        anchor_y="center",
    )
    label.position = (WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2 - 150)
    end_layer.add(label)

    # 处理点击重新开始的输入层
    class EndInputLayer(Layer):
        is_event_handler = True

        def on_mouse_press(self, x, y, b, m):
            director.replace(FadeTR(create_game_scene(), 1))

    end_scene.add(end_layer, z=0)
    end_scene.add(EndInputLayer(), z=1)
    return end_scene


if __name__ == "__main__":
    """程序主入口"""
    # 设置资源路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    pyglet.resource.path.append(script_dir)
    pyglet.resource.reindex()

    # 初始化导演（游戏窗口管理器）
    director.init(width=WINDOW_WIDTH, height=WINDOW_HEIGHT, caption="Gourmet Match-3")
    director.set_show_FPS(True)  # 显示FPS

    # 加载自定义字体
    try:
        pyglet.font.add_file(FONT_FILE)
    except Exception as e:
        logger.error(f"加载字体文件失败: {e}")

    # 启动游戏
    director.run(create_game_scene())
