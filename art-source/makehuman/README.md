# MakeHuman base data (CC0)

The starting point for the player characters' bodies (owner's decision, 12 Dec 2026: "Use MakeHuman base").
`tools/blender/mannequins/` reads these files; only the data is used, none of MakeHuman's or MPFB's code.

- `base.obj`: the hm08 base mesh. Its header states it was released as CC0 in September 2020.
- `targets/`: shape targets ("morphs"): the male macro targets (muscle, weight, height, proportions, young and old)
  and the detail targets for body and face. Text files of `vertex dx dy dz` lines, gzipped, in the OBJ's axes
  (y up, z forward, decimetres).
- `weights.game_engine.json`: skin weights for MakeHuman's game-engine skeleton (`"license": "CC0"`).
- `vertex_groups.json`: vertex ranges of the helper geometry and the joint cubes (small boxes whose centres are the
  skeleton's joints).
- `hm08.mirror`: each vertex's mirror twin.

Source: the data folder of MPFB 2.0.18 (MakeHuman Plugin For Blender), from
https://extensions.blender.org/add-ons/mpfb/ (downloaded 11 Dec 2026). Licence: CC0 for MakeHuman's core assets
(base mesh, targets, proxies) since 2020, per https://static.makehumancommunity.org/about/license.html and
https://static.makehumancommunity.org/oldsite/faq/what_changed_regarding_the_license_in_2020.html
("you are free to do as you see fit with the asset or derivates of the assets ... nor give attribution").
MakeHuman's code is AGPL and MPFB's is GPL; neither is copied here.
