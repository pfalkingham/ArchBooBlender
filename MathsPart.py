#this script is called by ArchBooMaker, and does the boolean-ing, calculations, and application of custom properties.

import bpy 
import math
import bmesh
from mathutils import Vector, Euler

def do_the_hard_part (my_track_name, left_or_right, foot_or_track, new_object_name):
    print("Booleaning and calculating variables")
    
#First up, select my_track_name, duplicate it, and rename the duplicate:

#oldCODE
#    # Select the object by name
#    obj = bpy.context.scene.objects.get (my_track_name)
#    # Deselect all other objects
#    bpy.ops.object.select_all (action='DESELECT')
#    # Make the object active and selected
#    bpy.context.view_layer.objects.active = obj
#    obj.select_set (True)
#    # Duplicate the object in place
#    bpy.ops.object.duplicate_move ()
#    # Get the duplicate object
#    dup = bpy.context.active_object
#    # Rename the duplicate object
#    dup.name = new_object_name
#    

##Next, we want to boolean the prism and the object to create our arch:  #this may need an if statement for foot or track
#    # Get the prism object by name
#    prism = bpy.context.scene.objects.get ("prism")
#    # Add a boolean modifier to the duplicate object
#    bool = dup.modifiers.new (name="Boolean", type="BOOLEAN")
#    # Set the modifier operation to difference
#    bool.operation = "INTERSECT"
#    # Set the modifier object to prism
#    bool.object = prism
#    #turn on self intersection:
#    bool.use_self = True
#    # Apply the modifier
#    bpy.ops.object.modifier_apply ({"object": dup}, modifier=bool.name) #We could comment this out to make things reversible.
#    #make prism and original object invisible in the viewport:
#    prism.hide_set(True)
#    obj.hide_set(True)


    #Set object and prism:
    context = bpy.context
    view_layer = context.view_layer
    obj = context.scene.objects.get (my_track_name)
    pris = context.scene.objects.get("prism")
    if obj is None or obj.type != 'MESH':
        raise RuntimeError("Model '%s' is not a mesh in this scene" % my_track_name)
    if pris is None:
        raise RuntimeError("No prism found - press 'Setup Prism' first")
    for name in ("mpLocatorA", "mpLocatorB", "heelLocator", "aUp", "bUp", "orientationLocator"):
        if context.scene.objects.get(name) is None:
            raise RuntimeError("Locator '%s' is missing - press 'Setup Prism' again" % name)

    #make sure the prism is visible and up to date before we read it
    pris.hide_set(False)
    view_layer.update()
    depsgraph = context.evaluated_depsgraph_get()

    #make a copy of the prism with its hooks baked in (no operators needed, so nothing
    #depends on what is selected/active).  Vertices are stored in world space.
    pris_eval = pris.evaluated_get(depsgraph)
    dup_mesh = bpy.data.meshes.new_from_object(pris_eval)
    dup_mesh.transform(pris_eval.matrix_world)
    dup_mesh.update()
    dup = bpy.data.objects.new(new_object_name, dup_mesh)
    (pris.users_collection[0] if pris.users_collection else context.collection).objects.link(dup)

    #apply the boolean difference to the duplicate prism:
    bool = dup.modifiers.new (name="Boolean", type="BOOLEAN")
    # Set the modifier operation to difference
    bool.operation = "DIFFERENCE"
    # Set the modifier object to the track or foot
    bool.object = obj
    bool.solver = 'EXACT'
    #Maybe allow self-intersection?
    #bool.use_self = True

    #If it's a track, invert the normals (and always invert them back afterwards, even on error):
    flip = (foot_or_track == 'TRACK')
    if flip:
        obj.data.flip_normals()
        obj.data.update()
    try:
        # Apply the modifier.  (The old bpy.ops...({"object": dup}, ...) override was removed in Blender 4.0)
        with context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
            bpy.ops.object.modifier_apply(modifier=bool.name)
    finally:
        if flip:
            obj.data.flip_normals()
            obj.data.update()

    #make prism and original object invisible in the viewport, and leave the new arch selected:
    pris.hide_set(True)
    obj.hide_set(True)
    for ob in view_layer.objects:
        ob.select_set(False)
    dup.select_set(True)
    view_layer.objects.active = dup



#set duplicate colour to red:
    # Get the existing material by name
    mat = bpy.data.materials.get ("Red")

    # If it does not exist, create a new one
    if mat is None:
        mat = bpy.data.materials.new (name="Red")
        mat.diffuse_color = (1, 0, 0, 1)

    # Assign the material to the duplicate object
    dup.active_material = mat
    


####CALCULATION TIME###

#Let's just grab those locators:
    mpa = bpy.context.scene.objects.get ("mpLocatorA")
    mpb = bpy.context.scene.objects.get ("mpLocatorB")
    mph = bpy.context.scene.objects.get ("heelLocator")
    mpaUp = bpy.context.scene.objects.get ("aUp")
    mpbUp = bpy.context.scene.objects.get ("bUp")
#I could keyframe the locators here, but I'm going to leave that out for now.


##some variables used in other calculations:
    mpMid = (mpa.location + mpb.location)/2
    axisMid = (mph.location + mpMid)/2
    mpUp = (mpaUp.location + mpbUp.location)/2 #mid point between the two upper locators
 
##AXIS LENGTH
    axis_length = (mpMid - mph.location).length

##MID AXIS DEPTH
    track_depth = axisMid.z*-1

##HEEL DEPTH
    heel_depth = mph.location.z*-1    

##MPa DEPTH
    mpa_depth = mpa.location.z*-1

##MPB DEPTH
    mpb_depth = mpb.location.z*-1
    
##RELATIVE MID DEPTH
    rel_depth = track_depth/axis_length

##PITCH
    axis = mpMid - mph.location
    pitch = math.degrees(math.asin(axis.z/axis_length))

##ROLL # will need an if statement for left or right.
    # read the constrained (visual) orientation of the orientationLocator straight from the depsgraph,
    # instead of duplicating it and applying the visual transform with operators
    ori = bpy.context.scene.objects.get("orientationLocator")
    view_layer.update()
    ori_eval = ori.evaluated_get(context.evaluated_depsgraph_get())
    rot = ori_eval.matrix_world.to_euler('XYZ', Euler((0.0, 0.0, 0.0), 'XYZ'))
    roll = math.degrees(rot.x) # get the local X rotation in degrees

    if left_or_right == 'LEFT':
        roll = roll*-1

##BASE AREA
    side1 = Vector(mpa.location-mph.location)
    side2 = Vector(mpb.location - mph.location)
    base_area = 0.5*((side1.cross(side2)).length)

##ARCHVOLUME
    #Need to use bmesh apparently
    # create a new bmesh object and fill it with mesh data
    me = dup.data
    bm = bmesh.new()
    bm.from_mesh(me)
    # apply world transformation matrix to bmesh
    bm.transform(dup.matrix_world)
    # triangulate faces for consistency
    bmesh.ops.triangulate(bm, faces=bm.faces)
    # initialize volume to zero
    volume = 0
    # loop through all faces in bmesh
    for f in bm.faces:
        # get the three vertices of the face
        v1 = f.verts[0].co
        v2 = f.verts[1].co
        v3 = f.verts[2].co
        # calculate the signed volume of the tetrahedron formed by the face and the origin
        volume += v1.dot(v2.cross(v3)) / 6

    # print result    
    print("Volume:", volume)

    # free bmesh memory    
    bm.free()
 
 
##RELATIVE ARCH VOLUME  (newest RAV is volume divided by area^1.5
    rav = 100*(volume/(pow(base_area, 1.5)))


    #Print out the values to the console - this is useful for debugging or copy-pasting for individual objects.
    print("RAV: ", rav)
    print("RMD: ", axisMid.z)
    print("pitch: ", pitch)
    print("Roll: ", roll)
    print("Arch Volume: ", volume)
    print("Base Area: ", base_area)
    print("Axis Length: ", axis_length)
    print("Mid Axis Depth: ", track_depth)
    print("Heel Depth: ", mph.location.z)
    print("mpA depth: ", mpa.location.z)
    print("mpB depth: ", mpb.location.z)
    print("side: ", left_or_right)

    #Assign variables to the object  
    dup["RAV"] = rav
    dup["RMD"] = track_depth
    dup["Pitch"] = pitch
    dup["Roll"] = roll
    dup["Arch Volume"] = volume
    dup["Base Area"] = base_area
    dup["Axis Length"] = axis_length
    dup["Mid Axis Depth"] = track_depth
    dup["Heel Depth"] = mph.location.z
    dup["mpA Depth"] = mpa.location.z
    dup["mpB Depth"] = mpb.location.z
    dup["Side"] = left_or_right

    return dup


##A PANEL ON THE OBJECT TO VIEW THE VALUES (only shown for objects that have them).
#This used to be re-registered inside every Calculate, and errored on every redraw
#for objects without the RAV properties.
class RAVPanel(bpy.types.Panel):
    bl_idname = "OBJECT_PT_rav_panel"
    bl_label = "RAV data"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "object"

    _float_props = (
        ("RAV", "RAV"), ("RMD", "Relative Mid Depth"), ("Pitch", "Pitch"), ("Roll", "Roll"),
        ("Arch Volume", "Arch Volume"), ("Base Area", "Base Area"), ("Axis Length", "Axis Length"),
        ("Mid Axis Depth", "Mid Axis Depth"), ("Heel Depth", "Heel Depth"),
        ("mpA Depth", "mpA Depth"), ("mpB Depth", "mpB Depth"),
    )

    @classmethod
    def poll(cls, context):
        return context.object is not None and "RAV" in context.object

    def draw(self, context):
        layout = self.layout
        panelobj = context.object
        #Show values, to 3 decimal places (for now)
        for key, label in self._float_props:
            if key in panelobj:
                layout.label(text=f"{label}: {panelobj[key]:.3f}")
        if "Side" in panelobj:
            layout.label(text=f"Side: {panelobj['Side']}")


def register():
    bpy.utils.register_class(RAVPanel)

def unregister():
    bpy.utils.unregister_class(RAVPanel)

