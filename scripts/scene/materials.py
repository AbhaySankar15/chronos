"""Surfaces. PLAIN has no texture: linear colour, roughness, metalness. TINT recolours a texture made in textures.py."""
PLAIN = {
    "woodwork": ((.055, .045, .035), .55, 0), "glass": ((.012, .015, .017), .06, 0), "blind": ((.42, .37, .27), .8, 0), "brass": ((.55, .38, .14), .35, 1),
    "bronze": ((.075, .055, .035), .45, .6), "iron": ((.022, .028, .024), .5, 0), "globe": ((.78, .76, .70), .25, 0), "dark": ((.006, .006, .006), .9, 0),
    "marble": ((.60, .58, .54), .35, 0), "pole": ((.45, .42, .36), .6, 0), "roof": ((.10, .095, .09), .95, 0), "steel": ((.27, .245, .22), .5, .35),
    "joint": ((.12, .11, .10), .95, 0), "timber": ((.09, .065, .045), .85, 0), "whitewash": ((.6, .58, .53), .8, 0), "insulator": ((.08, .16, .12), .2, 0),
    "ironwork": ((.035, .045, .038), .5, 0), "lantern": ((.62, .62, .56), .15, 0), "dial_dark": ((.06, .058, .052), .35, 0), "dial": ((.62, .60, .53), .4, 0), "paint_white": ((.62, .60, .54), .6, 0), "standin": ((.33, .32, .31), .95, 0),
    # painted wood, canvas and metal for shops, signs and vehicles
    "paint_cream": ((.52, .46, .34), .6, 0), "paint_black": ((.018, .017, .016), .5, 0), "paint_green": ((.028, .052, .037), .5, 0), "paint_red": ((.20, .035, .025), .5, 0),
    "paint_brown": ((.10, .055, .032), .55, 0), "paint_grey": ((.25, .245, .23), .65, 0), "paint_yellow": ((.45, .29, .07), .55, 0), "paint_haight": ((.36, .035, .022), .45, 0), "paint_hayes": ((.02, .07, .038), .45, 0), "paint_valencia": ((.20, .36, .47), .45, 0), "paint_blue": ((.045, .07, .12), .5, 0),
    "canvas": ((.46, .42, .33), .95, 0), "canvas_dark": ((.14, .135, .12), .95, 0), "canvas_red": ((.26, .075, .05), .95, 0), "gilt": ((.55, .38, .13), .4, .6),
    "copper": ((.10, .165, .13), .6, 0), "slate": ((.055, .058, .065), .7, 0), "plank": ((.28, .22, .15), .9, 0),
    # goods behind plate glass: dark, and as shiny as the glass in front of them
    "shown_dark": ((.012, .011, .010), .08, 0), "shown_green": ((.012, .017, .014), .08, 0), "shown_red": ((.026, .012, .010), .08, 0), "shown_pale": ((.050, .044, .034), .08, 0),
    "shown_wood": ((.026, .017, .011), .08, 0), "shown_white": ((.075, .070, .060), .08, 0), "shown_gilt": ((.042, .031, .015), .08, 0),
    "leather": ((.05, .03, .02), .6, 0), "distant": ((.27, .255, .235), 1, 0), "distant_dark": ((.16, .13, .115), 1, 0),
}
TEXTURES = {"ashlar", "stone", "terracotta", "setts", "asphalt", "pavement", "granite", "brick", "brick_pale", "plaster", "claytile"}
TINT = {                            # name: (texture, multiplier)
    "brownstone": ("stone", (.52, .345, .29)), "sandstone": ("stone", (1.0, .97, .90)), "brick_common": ("brick", (.80, .84, .86)), "brick_dark": ("brick", (.42, .44, .48)),
    "brick_pressed": ("brick", (.92, .84, .80)), "brick_buff": ("brick_pale", (1, .97, .90)), "brick_grey": ("brick_pale", (.72, .72, .72)), "brick_tan": ("brick_pale", (.50, .43, .35)),
    "white_paint": ("plaster", (.80, .775, .71)), "cream_paint": ("plaster", (.74, .66, .51)), "grey_paint": ("plaster", (.50, .50, .49)), "granite_warm": ("granite", (1.0, .96, .88)), "brown_paint": ("plaster", (.27, .19, .14)),
    "green_paint": ("plaster", (.24, .29, .23)), "dark_paint": ("plaster", (.13, .12, .115)), "ochre_paint": ("plaster", (.55, .43, .27)),
}


def texture(mat: str) -> tuple[str, tuple]:
    """The texture behind a surface and the colour it is multiplied by."""
    return TINT.get(mat, (mat, (1, 1, 1)))
