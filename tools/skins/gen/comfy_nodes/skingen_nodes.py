"""
Grimfall skin generator: a ComfyUI node of our own (copied into ComfyUI/custom_nodes by skingen.py).

SkinGenTiledNoise: the same noise patch in every frame slot of a packed grid of frames, so every frame starts
from the same randomness (plus its own pose), which keeps the look steady from frame to frame. Slots are given
in pixels and must sit on the latent grid (multiples of 16 for FLUX.2). Outside the slots: ordinary noise.
"""
import torch


class _TiledNoise:
    def __init__(self, seed, slot_w, slot_h, step_x, step_y, origin_x, origin_y, cols, rows, factor):
        self.seed = seed
        self.slot = (slot_w // factor, slot_h // factor)
        self.step = (step_x // factor, step_y // factor)
        self.origin = (origin_x // factor, origin_y // factor)
        self.grid = (cols, rows)

    def generate_noise(self, input_latent):
        lat = input_latent["samples"]
        shape = list(lat.shape)
        g = torch.Generator(device="cpu").manual_seed(self.seed + 1)
        noise = torch.randn(shape, dtype=torch.float32, generator=g, device="cpu")
        sw, sh = self.slot
        g2 = torch.Generator(device="cpu").manual_seed(self.seed)
        patch = torch.randn(shape[:-2] + [sh, sw], dtype=torch.float32, generator=g2, device="cpu")
        H, W = shape[-2], shape[-1]
        for r in range(self.grid[1]):
            for c in range(self.grid[0]):
                x = self.origin[0] + c * self.step[0]
                y = self.origin[1] + r * self.step[1]
                if x + sw <= W and y + sh <= H:
                    noise[..., y:y + sh, x:x + sw] = patch
        return noise.to(dtype=lat.dtype)


class SkinGenTiledNoise:
    @classmethod
    def INPUT_TYPES(cls):
        i = lambda d: ("INT", {"default": d, "min": 0, "max": 1 << 20})
        return {"required": {
            "noise_seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            "slot_w": i(256), "slot_h": i(256), "step_x": i(288), "step_y": i(288),
            "origin_x": i(32), "origin_y": i(32), "cols": i(1), "rows": i(1),
            "latent_factor": ("INT", {"default": 16, "min": 1, "max": 64}),
        }}

    RETURN_TYPES = ("NOISE",)
    FUNCTION = "make"
    CATEGORY = "skingen"

    def make(self, noise_seed, slot_w, slot_h, step_x, step_y, origin_x, origin_y, cols, rows, latent_factor):
        return (_TiledNoise(noise_seed, slot_w, slot_h, step_x, step_y, origin_x, origin_y, cols, rows, latent_factor),)


class _SameNoise:
    def __init__(self, seed):
        self.seed = seed

    def generate_noise(self, input_latent):
        lat = input_latent["samples"]
        shape = list(lat.shape)
        g = torch.Generator(device="cpu").manual_seed(self.seed)
        one = torch.randn([1] + shape[1:], dtype=torch.float32, generator=g, device="cpu")
        return one.repeat([shape[0]] + [1] * (len(shape) - 1)).to(dtype=lat.dtype)


class SkinGenSameNoise:
    """The same noise for every picture of a batch (each frame its own picture), so every frame starts from the same
    randomness. Pictures of a batch don't attend to each other, so unlike a grid this can't confuse the model."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"noise_seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff})}}

    RETURN_TYPES = ("NOISE",)
    FUNCTION = "make"
    CATEGORY = "skingen"

    def make(self, noise_seed):
        return (_SameNoise(noise_seed),)


NODE_CLASS_MAPPINGS = {"SkinGenTiledNoise": SkinGenTiledNoise, "SkinGenSameNoise": SkinGenSameNoise}
NODE_DISPLAY_NAME_MAPPINGS = {"SkinGenTiledNoise": "Skin generator: same noise in every grid slot (breaks FLUX.2)",
                              "SkinGenSameNoise": "Skin generator: same noise for every picture of a batch"}
