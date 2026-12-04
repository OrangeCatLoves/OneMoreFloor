"""The ten base designs: five young men and five young women in the Trivia concept's style (Claude Code, 4 Dec 2026).

Designs 1 and 2 of each are the four players in the concept images; 3 to 5 are new, in the same vibe. Each design
is a face (heads.Face overrides), a hair style and colour, a beard (men), eye colour, a default skin tone and a
default outfit. Every outfit, colour and accessory can be swapped in the configurator.
"""
import heads
from sdf import v3

SKIN_TONES = [
    ("Porcelain", (0.86, 0.66, 0.56)),
    ("Peach", (0.80, 0.55, 0.42)),
    ("Warm beige", (0.74, 0.50, 0.36)),
    ("Golden", (0.68, 0.45, 0.29)),
    ("Olive", (0.60, 0.41, 0.27)),
    ("Tan", (0.52, 0.33, 0.21)),
    ("Brown", (0.38, 0.23, 0.14)),
    ("Deep brown", (0.24, 0.14, 0.09)),
]

HAIR_COLOURS = [
    ("Black", (0.025, 0.020, 0.018)),
    ("Dark brown", (0.050, 0.030, 0.020)),
    ("Brown", (0.085, 0.045, 0.024)),
    ("Chestnut", (0.150, 0.065, 0.030)),
    ("Auburn", (0.240, 0.070, 0.030)),
    ("Blonde", (0.500, 0.330, 0.150)),
    ("Plum", (0.100, 0.040, 0.110)),
    ("Grey", (0.330, 0.320, 0.320)),
]

EYE_COLOURS = {"brown": (0.21, 0.105, 0.045), "dark": (0.11, 0.058, 0.030), "hazel": (0.27, 0.18, 0.07),
               "green": (0.15, 0.27, 0.11), "blue": (0.12, 0.25, 0.44)}

DESIGNS = {
    "M1": dict(female=False, name="Quiff & beard", note="The teal-hoodie player in the concept.",
               face={}, hair=heads.hair_quiff, hair_colour="Brown", beard=0.0058, eyes="brown", skin="Peach",
               outfit=dict(top="ZipHoodie", top_colour="Teal", bottom="Cargo", shoes="Boots", accessories=["Backpack"])),
    "M2": dict(female=False, name="Curls & short beard", note="The red-hoodie player in the concept.",
               face=dict(face_w=0.072, nose_tip=(v3(0, -0.108, -0.026), 0.0175), nose_wings=0.0125, lip=0.0042, brow=1.05),
               hair=heads.hair_curly, hair_colour="Black", beard=0.0036, eyes="dark", skin="Tan",
               outfit=dict(top="ZipHoodie", top_colour="Coral", bottom="Cargo", shoes="Boots", accessories=["Backpack"])),
    "M3": dict(female=False, name="Crop & glasses", note="New: a rounder face, clean-shaven, round glasses.",
               face=dict(face_w=0.074, cheeks=1.2, jaw=((0, -0.032, -0.074), (0.058, 0.060, 0.034)), jaw_corners=False,
                         chin=((0, -0.069, -0.090), (0.024, 0.020, 0.019)), nose_tip=(v3(0, -0.107, -0.024), 0.0160),
                         nose_wings=0.012, lip=0.0046, brow=0.9, smile_lines=0.7),
               hair=heads.hair_crop, hair_colour="Black", beard=0.0, eyes="dark", skin="Brown",
               outfit=dict(top="Varsity", top_colour="Navy", bottom="Jeans", shoes="Sneakers", accessories=["Glasses"])),
    "M4": dict(female=False, name="Shaggy waves & stubble", note="New: a long face, middle-parted waves, light stubble.",
               face=dict(cranium=(0.080, 0.098, 0.103), face_w=0.066, jaw=((0, -0.032, -0.081), (0.052, 0.058, 0.038)),
                         chin=((0, -0.071, -0.099), (0.022, 0.019, 0.021)), nose_tip=(v3(0, -0.109, -0.026), 0.0165),
                         nose_bridge=0.0085, brow=0.85, brow_lift=0.002, stubble=0.8),
               hair=heads.hair_shaggy, hair_colour="Chestnut", beard=0.0, eyes="hazel", skin="Olive",
               outfit=dict(top="Crewneck", top_colour="Forest", bottom="Joggers", shoes="Sneakers", accessories=["Headphones"])),
    "M5": dict(female=False, name="Two-block & fringe", note="New: a softer face, straight brows, a fringe.",
               face=dict(face_w=0.068, cheeks=1.1, eye_r=0.0172, jaw=((0, -0.032, -0.073), (0.052, 0.057, 0.034)), jaw_corners=False,
                         chin=((0, -0.068, -0.089), (0.021, 0.018, 0.018)), nose_tip=(v3(0, -0.104, -0.022), 0.0150),
                         nose_bridge=0.0075, nose_wings=0.0105, brow=0.9, brow_lift=-0.001, smile_lines=0.6),
               hair=heads.hair_twoblock, hair_colour="Black", beard=0.0, eyes="dark", skin="Warm beige",
               outfit=dict(top="Pullover", top_colour="Charcoal", bottom="Cargo", shoes="HighTops", accessories=["Watch"])),
    "F1": dict(female=True, name="Messy bun", note="The mustard-hoodie player in the concept.",
               face={}, hair=heads.hair_bun, hair_colour="Brown", beard=0.0, eyes="brown", skin="Warm beige",
               outfit=dict(top="ZipHoodie", top_colour="Mustard", bottom="Cargo", shoes="Boots", accessories=["Backpack", "Earrings"])),
    "F2": dict(female=True, name="High ponytail", note="The lavender-hoodie player in the concept.",
               face=dict(face_w=0.062, eye_r=0.0186, nose_tip=(v3(0, -0.102, -0.017), 0.0135), lip=0.0044),
               hair=heads.hair_ponytail, hair_colour="Plum", beard=0.0, eyes="green", skin="Porcelain",
               outfit=dict(top="ZipHoodie", top_colour="Lavender", bottom="Cargo", shoes="Boots", accessories=["Backpack"])),
    "F3": dict(female=True, name="Afro puff", note="New: a big puff of curls, full lips, a headband.",
               face=dict(face_w=0.066, cheeks=1.15, nose_tip=(v3(0, -0.103, -0.021), 0.0155), nose_wings=0.0115, lip=0.0052,
                         jaw=((0, -0.034, -0.071), (0.050, 0.055, 0.033))),
               hair=heads.hair_afro_puff, hair_colour="Black", beard=0.0, eyes="dark", skin="Deep brown",
               outfit=dict(top="Crewneck", top_colour="Coral", bottom="Jeans", shoes="Sneakers", accessories=["Earrings"])),
    "F4": dict(female=True, name="Long waves", note="New: long loose waves, an oval face.",
               face=dict(cranium=(0.077, 0.094, 0.098), face_w=0.061, chin=((0, -0.069, -0.092), (0.019, 0.017, 0.018)),
                         nose_tip=(v3(0, -0.104, -0.020), 0.0140), lip=0.0046, brow=0.95),
               hair=heads.hair_long, hair_colour="Chestnut", beard=0.0, eyes="hazel", skin="Golden",
               outfit=dict(top="Varsity", top_colour="Teal", bottom="Joggers", shoes="Sneakers", accessories=["Watch"])),
    "F5": dict(female=True, name="Bob & bangs", note="New: a round face, a chin-length bob with blunt bangs, freckles.",
               face=dict(face_w=0.066, cheeks=1.15, eye_r=0.0188, nose_tip=(v3(0, -0.101, -0.018), 0.0130), lip=0.0040,
                         chin=((0, -0.067, -0.086), (0.021, 0.018, 0.017)), freckles=True),
               hair=heads.hair_bob, hair_colour="Auburn", beard=0.0, eyes="blue", skin="Porcelain",
               outfit=dict(top="Pullover", top_colour="Burgundy", bottom="Cargo", shoes="HighTops", accessories=["Glasses"])),
}
