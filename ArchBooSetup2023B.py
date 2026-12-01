# Setup script for RAVBlender.  Written by Peter Falkingham, based on Steve Gatesy's Maya version, and with coding help from ChatGPT!
#
# Updated for Blender 4.x/5.x:
#  - the upper locators are now driven directly by the three lower locators (cross product),
#    rather than by the prism's own face normal.  The old way was a dependency cycle
#    (prism -> hooks -> upper locators -> drivers -> prism), which newer Blender no longer tolerates.
#  - the prism mesh is built explicitly so vertex/face order doesn't depend on the cylinder primitive.
#  - old objects are removed directly rather than via select + delete (which also deleted
#    anything else the user happened to have selected).

import bpy
from mathutils import Matrix, Vector

LOCATOR_NAMES = ("heelLocator", "mpLocatorA", "mpLocatorB")
UPPER_NAMES = ("heelUp", "aUp", "bUp")
HIDDEN_COLLECTION = "hiddenLocators"


def _remove_existing():
    for name in ("prism",) + UPPER_NAMES + LOCATOR_NAMES + ("orientationLocator",):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0 and isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)

    sub_coll = bpy.data.collections.get(HIDDEN_COLLECTION)
    if sub_coll is not None:
        for ob in list(sub_coll.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(sub_coll)


def _new_empty(collection, name, location, size=1.0):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = 'PLAIN_AXES'
    ob.empty_display_size = size
    ob.location = location
    collection.objects.link(ob)
    return ob


def _add_upper_drivers(upper, base_prefix, heelLoc, aLoc, bLoc, prism):
    """Drive 'upper' so it sits above its lower locator, perpendicular to the
    plane through the three lower locators.  base_prefix is 'h', 'a' or 'b'."""
    # normal = (B - H) x (A - H), which points 'up' when mpLocatorA is left of mpLocatorB
    cross = (
        "(by-hy)*(az-hz)-(bz-hz)*(ay-hy)",
        "(bz-hz)*(ax-hx)-(bx-hx)*(az-hz)",
        "(bx-hx)*(ay-hy)-(by-hy)*(ax-hx)",
    )
    # (pow() rather than ** keeps this a "simple expression", so it works without Auto Run Python Scripts)
    length = "max(sqrt(pow(%s,2)+pow(%s,2)+pow(%s,2)),1e-9)" % cross

    fcurves = upper.driver_add("location")
    for index, fcurve in enumerate(fcurves):
        drv = fcurve.driver
        drv.type = 'SCRIPTED'
        for prefix, target in (("h", heelLoc), ("a", aLoc), ("b", bLoc)):
            for axis in "xyz":
                var = drv.variables.new()
                var.name = prefix + axis
                var.type = 'TRANSFORMS'
                var.targets[0].id = target
                var.targets[0].transform_type = 'LOC_' + axis.upper()
                var.targets[0].transform_space = 'WORLD_SPACE'
        var = drv.variables.new()
        var.name = 'h'
        var.type = 'SINGLE_PROP'
        var.targets[0].id = prism
        var.targets[0].data_path = '["prismHeight"]'
        # same height as before: (prism scale + 1), where prism scale = prismHeight / 2
        drv.expression = "%s+(h/2+1)*(%s)/%s" % (base_prefix + "xyz"[index], cross[index], length)


def setup_prism():

    context = bpy.context

    ###Check if bits exist, and if so, delete
    _remove_existing()

    #Get rid of dumb relationship lines (in every 3D view we can find):
    screen = context.screen
    if screen is not None:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.overlay.show_relationship_lines = False

    curr_coll = context.collection

    ###Now do script
    #create locators
    heelLoc = _new_empty(curr_coll, "heelLocator", (0, -2, 0))
    aLoc = _new_empty(curr_coll, "mpLocatorA", (-1, 1, 0))
    bLoc = _new_empty(curr_coll, "mpLocatorB", (1, 1, 0))

    #create prism.  Vertex order: 0/1 heel low/high, 2/3 mpA low/high, 4/5 mpB low/high
    verts = [(0, -2, -1), (0, -2, 1), (-1, 1, -1), (-1, 1, 1), (1, 1, -1), (1, 1, 1)]
    faces = [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 1, 0), (1, 5, 3), (0, 2, 4)]
    mesh = bpy.data.meshes.new("prism")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("prism", mesh)
    obj.location = (0, 0, 1)
    curr_coll.objects.link(obj)

    # custom property that sets how tall the prism is
    obj["prismHeight"] = 2.00

    #Set up vertex groups to attach hooks to
    groups = (
        ("vertexGrp_HeelLow", 0), ("vertexGrp_ALow", 2), ("vertexGrp_BLow", 4),
        ("vertexGrp_HeelHigh", 1), ("vertexGrp_AHigh", 3), ("vertexGrp_BHigh", 5),
    )
    for group_name, vert_index in groups:
        obj.vertex_groups.new(name=group_name).add([vert_index], 1.0, "REPLACE")

    #create upper locators (small, in their own collection to keep the outliner tidy)
    sub_coll = bpy.data.collections.new(HIDDEN_COLLECTION)
    curr_coll.children.link(sub_coll)
    hUpLoc = _new_empty(sub_coll, "heelUp", (0, -2, 2), 0.2)
    aUpLoc = _new_empty(sub_coll, "aUp", (-1, 1, 2), 0.2)
    bUpLoc = _new_empty(sub_coll, "bUp", (1, 1, 2), 0.2)

    #hook the six vertices to the six locators
    hooks = (
        ("heelHook", heelLoc, "vertexGrp_HeelLow"),
        ("mpAHook", aLoc, "vertexGrp_ALow"),
        ("mpBHook", bLoc, "vertexGrp_BLow"),
        ("heelUpHook", hUpLoc, "vertexGrp_HeelHigh"),
        ("mpuAHook", aUpLoc, "vertexGrp_AHigh"),
        ("mpuBHook", bUpLoc, "vertexGrp_BHigh"),
    )
    group_vert = dict(groups)
    for hook_name, hook_object, group_name in hooks:
        mod = obj.modifiers.new(hook_name, "HOOK")
        mod.object = hook_object
        mod.vertex_group = group_name
        mod.strength = 1.
        # make the vertex sit exactly on its locator, wherever the locator goes
        mod.matrix_inverse = Matrix.Translation(-Vector(verts[group_vert[group_name]]))

    ##
    #drivers!  Upper locators follow the lower ones, offset along the base-triangle normal.
    ##
    _add_upper_drivers(hUpLoc, "h", heelLoc, aLoc, bLoc, obj)
    _add_upper_drivers(aUpLoc, "a", heelLoc, aLoc, bLoc, obj)
    _add_upper_drivers(bUpLoc, "b", heelLoc, aLoc, bLoc, obj)

    #drive prism scale with prismHeight
    for fcurve in obj.driver_add("scale"):
        var = fcurve.driver.variables.new()
        var.name = 'scaleDriver'
        var.type = 'SINGLE_PROP'
        var.targets[0].id = obj
        var.targets[0].data_path = '["prismHeight"]'
        fcurve.driver.expression = "scaleDriver/2"

    #make the prism and upper locators not selectable
    obj.hide_select = True
    aUpLoc.hide_select = True
    bUpLoc.hide_select = True
    hUpLoc.hide_select = True

    ###check if material exists, and if not, create and apply to prism.
    prismat = bpy.data.materials.get("PrismYellow")
    if prismat is None:
        prismat = bpy.data.materials.new(name="PrismYellow")
        prismat.diffuse_color = (0.5, 0.5, 0, 1)
    obj.active_material = prismat

    ###Create and attach orientationLocator
    ori = _new_empty(sub_coll, "orientationLocator", (0, 0, 0))

    # Add a copy location constraint to make the orientationLocator copy the location of mpa
    copy_loc_mpa = ori.constraints.new('COPY_LOCATION')
    copy_loc_mpa.target = aLoc

    # Add another copy location constraint to make the orientationLocator copy the location of mpb with influence 0.5
    copy_loc_mpb = ori.constraints.new('COPY_LOCATION')
    copy_loc_mpb.target = bLoc
    copy_loc_mpb.influence = 0.5

    #now point it at mph
    orient_h = ori.constraints.new('DAMPED_TRACK')
    orient_h.target = heelLoc
    orient_h.track_axis = 'TRACK_X'

    #now use mpa:
    orient_a = ori.constraints.new('LOCKED_TRACK')
    orient_a.target = aLoc
    orient_a.track_axis = 'TRACK_NEGATIVE_Y'
    orient_a.lock_axis = 'LOCK_X'

    # leave the heel locator selected and active, ready to be placed
    context.view_layer.update()
    for ob in context.view_layer.objects:
        if ob is not None:
            ob.select_set(False)
    heelLoc.select_set(True)
    context.view_layer.objects.active = heelLoc

    return {'FINISHED'}

def register(): pass

def unregister(): pass
