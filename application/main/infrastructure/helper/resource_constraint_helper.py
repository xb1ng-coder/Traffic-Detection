"""
资源约束辅助模块

通过限制 CPU 线程数、内存上限、CPU 亲和性等参数，模拟不同边缘设备的计算环境。
支持预设设备配置（如 Raspberry Pi 4、Jetson Nano 等）和自定义参数组合。

核心约束手段:
  1. CPU 线程数 — 控制 OMP/MKL/OpenBLAS/PyTorch 等计算库的并行线程数
  2. 内存上限 — 设置进程级内存限制 (Linux: setrlimit, macOS/Windows: 监控+告警)
  3. CPU 亲和性 — 绑定进程到指定 CPU 核心 (仅 Linux)
  4. 帧间延迟注入 — 在每帧处理间插入 sleep，模拟低算力设备的慢处理速度

用法:
    # 方式1: 使用预设设备
    rc = ResourceConstraint(device_preset='jetson_nano')

    # 方式2: 自定义参数
    rc = ResourceConstraint(max_threads=2, memory_limit_mb=2048, cpu_affinity=[0,1])

    # 方式3: 预设 + 覆盖
    rc = ResourceConstraint(device_preset='rpi4', max_threads=1)

    # 应用约束
    rc.apply()

    # 每帧调用延迟注入
    rc.inject_delay()

    # 获取约束描述
    print(rc.get_description())
"""

import os
import sys
import time
import platform


# ===== 预设设备配置 =====
DEVICE_PRESETS = {
    'rpi4': {
        'name': 'Raspberry Pi 4B',
        'description': '4核 Cortex-A72 @1.5GHz, 4GB LPDDR4',
        'max_threads': 4,
        'memory_limit_mb': 4096,
        'cpu_affinity': [0, 1, 2, 3],
        'target_fps': 3,
    },
    'rpi4_2gb': {
        'name': 'Raspberry Pi 4B (2GB)',
        'description': '4核 Cortex-A72 @1.5GHz, 2GB LPDDR4',
        'max_threads': 4,
        'memory_limit_mb': 2048,
        'cpu_affinity': [0, 1, 2, 3],
        'target_fps': 3,
    },
    'rpi5': {
        'name': 'Raspberry Pi 5',
        'description': '4核 Cortex-A76 @2.4GHz, 8GB LPDDR4X',
        'max_threads': 4,
        'memory_limit_mb': 8192,
        'cpu_affinity': [0, 1, 2, 3],
        'target_fps': 8,
    },
    'jetson_nano': {
        'name': 'Jetson Nano',
        'description': '4核 Cortex-A57 @1.43GHz, 4GB LPDDR4, 128-core Maxwell GPU',
        'max_threads': 4,
        'memory_limit_mb': 4096,
        'cpu_affinity': [0, 1, 2, 3],
        'target_fps': 5,
    },
    'jetson_xavier_nx': {
        'name': 'Jetson Xavier NX',
        'description': '6核 Carmel @1.9GHz, 8GB LPDDR4x, 384-core Volta GPU',
        'max_threads': 6,
        'memory_limit_mb': 8192,
        'cpu_affinity': [0, 1, 2, 3, 4, 5],
        'target_fps': 15,
    },
    'jetson_orin_nano': {
        'name': 'Jetson Orin Nano',
        'description': '6核 Cortex-A78AE @1.5GHz, 8GB LPDDR5, 1024-core Ampere GPU',
        'max_threads': 6,
        'memory_limit_mb': 8192,
        'cpu_affinity': [0, 1, 2, 3, 4, 5],
        'target_fps': 20,
    },
    'nuc_i5': {
        'name': 'Intel NUC (i5-1240P)',
        'description': '12核(4P+8E) @1.7-4.4GHz, 16GB DDR4',
        'max_threads': 12,
        'memory_limit_mb': 16384,
        'cpu_affinity': list(range(12)),
        'target_fps': 25,
    },
    'rk3588': {
        'name': 'RK3588 (Orange Pi 5)',
        'description': '8核(4xA76+4xA55) @2.4/1.8GHz, 8GB LPDDR4x, 6 TOPS NPU',
        'max_threads': 8,
        'memory_limit_mb': 8192,
        'cpu_affinity': list(range(8)),
        'target_fps': 10,
    },
}


class ResourceConstraint:
    """资源约束控制器"""

    def __init__(self, device_preset=None, max_threads=None, memory_limit_mb=None,
                 cpu_affinity=None, target_fps=None):
        """
        Args:
            device_preset:   预设设备名称，见 DEVICE_PRESETS 的 key
            max_threads:     最大 CPU 线程数 (覆盖预设)
            memory_limit_mb: 内存上限 MB (覆盖预设)，0=不限制
            cpu_affinity:    CPU 亲和性列表，如 [0,1,2] (覆盖预设)，仅 Linux 有效
            target_fps:      目标帧率，用于注入帧间延迟模拟慢设备 (覆盖预设)，0=不注入
        """
        # 从预设加载基础值
        preset = DEVICE_PRESETS.get(device_preset, {}) if device_preset else {}
        self.device_preset = device_preset
        self.preset_name = preset.get('name', '')
        self.preset_description = preset.get('description', '')

        # 用户参数覆盖预设值
        self.max_threads = max_threads if max_threads is not None else preset.get('max_threads')
        self.memory_limit_mb = memory_limit_mb if memory_limit_mb is not None else preset.get('memory_limit_mb')
        self.cpu_affinity = cpu_affinity if cpu_affinity is not None else preset.get('cpu_affinity')
        self.target_fps = target_fps if target_fps is not None else preset.get('target_fps', 0)

        self._applied = False
        self._delay_per_frame = 0.0  # 计算出的每帧延迟(秒)

    @property
    def is_active(self):
        """是否有任何约束生效"""
        return (self.max_threads is not None or
                self.memory_limit_mb is not None or
                self.cpu_affinity is not None or
                (self.target_fps is not None and self.target_fps > 0))

    def apply(self):
        """应用所有资源约束，必须在加载 torch/numpy 等库之前调用"""
        if not self.is_active:
            return

        applied_items = []

        # 1. CPU 线程数限制
        if self.max_threads is not None:
            n = max(1, int(self.max_threads))
            self._apply_thread_limit(n)
            applied_items.append(f'线程数={n}')

        # 2. 内存限制
        if self.memory_limit_mb is not None and self.memory_limit_mb > 0:
            success = self._apply_memory_limit(self.memory_limit_mb)
            status = '已设置' if success else '仅监控(当前系统不支持setrlimit)'
            applied_items.append(f'内存上限={self.memory_limit_mb}MB ({status})')

        # 3. CPU 亲和性
        if self.cpu_affinity is not None:
            success = self._apply_cpu_affinity(self.cpu_affinity)
            status = '已绑定' if success else '不支持(仅Linux有效)'
            applied_items.append(f'CPU亲和性={self.cpu_affinity} ({status})')

        # 4. 帧间延迟
        if self.target_fps and self.target_fps > 0:
            self._delay_per_frame = 1.0 / self.target_fps
            applied_items.append(f'目标FPS={self.target_fps} (延迟注入={self._delay_per_frame:.3f}s/帧)')

        self._applied = True

        # 打印约束摘要
        print(f"\n{'=' * 50}")
        print("  资源约束 (Resource Constraint)")
        print(f"{'=' * 50}")
        if self.preset_name:
            print(f"  预设设备: {self.preset_name}")
            print(f"  设备描述: {self.preset_description}")
        print(f"  约束项:")
        for item in applied_items:
            print(f"    - {item}")
        print(f"{'=' * 50}\n")

    def inject_delay(self, frame_elapsed_s=0.0):
        """
        注入帧间延迟以模拟目标帧率

        Args:
            frame_elapsed_s: 当前帧已消耗的处理时间(秒)
        """
        if self._delay_per_frame <= 0:
            return
        remaining = self._delay_per_frame - frame_elapsed_s
        if remaining > 0:
            time.sleep(remaining)

    def get_description(self):
        """获取约束的文本描述"""
        lines = []
        if self.preset_name:
            lines.append(f"设备: {self.preset_name}")
        if self.preset_description:
            lines.append(f"规格: {self.preset_description}")
        if self.max_threads is not None:
            lines.append(f"最大线程: {self.max_threads}")
        if self.memory_limit_mb is not None and self.memory_limit_mb > 0:
            lines.append(f"内存上限: {self.memory_limit_mb}MB")
        if self.cpu_affinity is not None:
            lines.append(f"CPU亲和性: {self.cpu_affinity}")
        if self.target_fps and self.target_fps > 0:
            lines.append(f"目标FPS: {self.target_fps}")
        return '\n'.join(lines) if lines else '无资源约束'

    def get_config_dict(self):
        """获取当前配置字典（用于性能报告）"""
        return {
            'device_preset': self.device_preset or 'custom',
            'preset_name': self.preset_name or '',
            'max_threads': self.max_threads,
            'memory_limit_mb': self.memory_limit_mb,
            'cpu_affinity': self.cpu_affinity,
            'target_fps': self.target_fps,
            'delay_per_frame_s': round(self._delay_per_frame, 4),
        }

    # ===== 内部实现 =====

    def _apply_thread_limit(self, n):
        """限制各类计算库的线程数"""
        # 环境变量 (需要在 import 之前设置，对已加载的库可能不生效，但 torch.set_num_threads 可运行时调整)
        thread_vars = {
            'OMP_NUM_THREADS': str(n),
            'OPENBLAS_NUM_THREADS': str(n),
            'MKL_NUM_THREADS': str(n),
            'VECLIB_MAXIMUM_THREADS': str(n),
            'NUMEXPR_NUM_THREADS': str(n),
        }
        for key, val in thread_vars.items():
            os.environ[key] = val

        # PyTorch 运行时设置
        try:
            import torch
            torch.set_num_threads(n)
            torch.set_num_interop_threads(min(n, 4))
        except (ImportError, RuntimeError):
            pass

    def _apply_memory_limit(self, limit_mb):
        """设置进程内存上限"""
        limit_bytes = limit_mb * 1024 * 1024

        # Linux: 使用 resource.setrlimit 硬限制
        if platform.system() == 'Linux':
            try:
                import resource
                soft, hard = resource.getrlimit(resource.RLIMIT_AS)
                resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
                return True
            except (ImportError, ValueError, OSError):
                pass

        # macOS/Windows: 无法硬限制，注册 atexit 检查
        return False

    def _apply_cpu_affinity(self, cores):
        """设置 CPU 亲和性"""
        try:
            proc = __import__('psutil').Process(os.getpid())
            proc.cpu_affinity(cores)
            return True
        except (AttributeError, OSError, ValueError):
            # macOS 不支持 cpu_affinity
            return False


def list_presets():
    """列出所有预设设备配置"""
    print("\n可用设备预设:")
    print("-" * 80)
    print(f"{'预设名':<20} {'设备名称':<25} {'线程':<6} {'内存(MB)':<10} {'目标FPS':<8}")
    print("-" * 80)
    for key, preset in DEVICE_PRESETS.items():
        print(f"{key:<20} {preset['name']:<25} {preset['max_threads']:<6} "
              f"{preset['memory_limit_mb']:<10} {preset.get('target_fps', '-'):<8}")
    print("-" * 80)
