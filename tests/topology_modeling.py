"""Exercise topology decisions through querschnitte, falten and the saved Blender files."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def blender_fixture(action):
    import bpy
    from mathutils import Vector
    if action == "rig":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=9, size=1)
        cloth = bpy.context.object
        cloth.name = "Garment"
        cloth.data.uv_layers.active.name = "Paint"
        group = cloth.vertex_groups.new(name="Bend")
        for v in cloth.data.vertices:
            group.add([v.index], v.co.y+.5, "REPLACE")
        cloth.shape_key_add(name="Basis")
        key = cloth.shape_key_add(name="Existing wrinkle")
        key.data[11].co.z += .015
        bpy.ops.object.armature_add()
        arm = bpy.context.object
        arm.data.bones[0].name = "Bend"
        bone = arm.pose.bones["Bend"]
        bone.rotation_mode = "XYZ"
        for frame, angle in ((1,0),(9,.42)):
            bone.rotation_euler.x = angle
            bone.keyframe_insert("rotation_euler", frame=frame)
        mod = cloth.modifiers.new("Rig", "ARMATURE")
        mod.object = arm
        bpy.context.scene.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
    elif action == "check_rig":
        cloth = bpy.data.objects["Garment"]
        assert cloth.modifiers["Rig"].type == "ARMATURE"
        assert all(abs(v.groups[0].weight - (v.co.y+.5)) < 1e-6 for v in cloth.data.vertices)
        assert abs(cloth.data.shape_keys.key_blocks["Existing wrinkle"].data[11].co.z - .015) < 1e-6
        assert cloth.data.uv_layers["Paint"] and len(cloth.data.uv_layers) >= 2
        assert cloth.data.shape_keys.key_blocks["Folds"].value == 1
        points = []
        for frame in (1,9):
            bpy.context.scene.frame_set(frame)
            ob = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
            points.append([v.co.copy() for v in ob.data.vertices])
        assert max((a-b).length for a,b in zip(*points)) > .05
    elif action == "check_hole":
        ob = bpy.data.objects["Frame"].evaluated_get(bpy.context.evaluated_depsgraph_get())
        origin = Vector((0,0,1.5))
        assert not ob.ray_cast(origin, Vector((0,0,-1)))[0], "Bore closed"
        origin.x = .7
        assert ob.ray_cast(origin, Vector((0,0,-1)))[0], "Outer plate disappeared"
    elif action == "world_offset":
        from mesh_topology import optimize_static, preserve_deformation
        scene = bpy.context.scene
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = .01
        reports = []
        bounds = []
        for offset in ((0, 0, 0), (1e8, -1e8, 1e8)):
            bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2)
            obj = bpy.context.object
            obj.location = offset
            obj.scale = (.5, 2, 3)
            obj.rotation_euler.z = math.pi/2
            bpy.context.view_layer.update()
            reports.append(optimize_static(obj))
            pose = preserve_deformation(obj)["posen"][0]
            bounds.append(pose["grenzen_m"])
            for i, radius in enumerate((.02,.005,0)):
                # World translation comes from Blender; multiplication/addition for
                # the expected bounds must retain the centimetre-scale detail.
                origin = offset[i] * scene.unit_settings.scale_length
                for actual, expected in zip(pose["grenzen_m"][i], (origin-radius, origin+radius)):
                    assert math.isclose(actual, expected, rel_tol=0, abs_tol=1e-8), (actual, expected)
        assert reports[0] == reports[1] and reports[0]["entscheidung"] == "optimiert", reports
        print("Translation-invariant optimization and absolute pose bounds:", bounds)
    elif action == "protected":
        from mesh_topology import _assess, _features, _metric_mesh, optimize_static
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16)
        ob = bpy.context.object
        ob.data.edges[37].use_seam = True
        reference = _metric_mesh(ob, ob.data)
        original_features = _features(ob.data)
        mod = ob.modifiers.new("Damaged low-poly", "DECIMATE")
        mod.ratio = .5
        graph = bpy.context.evaluated_depsgraph_get()
        reduced = bpy.data.meshes.new_from_object(ob.evaluated_get(graph))
        for edge in reduced.edges:
            edge.use_seam = False
        check = _assess(ob, reduced, reference, original_features,
                        dict(mass_m=1, oberflaeche_m=1, silhouette_m=1))
        assert check["dreiecke"] < len(reference[1]) and check["entscheidung"] == "schutzmerkmal_verloren", check
        assert ob.data.edges[37].use_seam
        print("Rejected candidate with lost marked UV seam:", check)
        # An interior UV kink changes interpolated paint across a planar face
        # even when every island boundary and every geometric dimension matches.
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2)
        grid = bpy.context.object
        layer = grid.data.uv_layers.active
        central = min(grid.data.vertices, key=lambda v: v.co.length).index
        for loop in grid.data.loops:
            if loop.vertex_index == central:
                layer.uv[loop.index].vector.x += .13
        source = grid.data
        uv = [corner.vector.copy() for corner in layer.uv]
        assert optimize_static(grid)["entscheidung"] == "quell_uv_erhalten"
        assert grid.data == source and uv == [corner.vector.copy() for corner in layer.uv]
        for loop in grid.data.loops:
            v = grid.data.vertices[loop.vertex_index]
            layer.uv[loop.index].vector = ((v.co.x+1)/2,(v.co.y+1)/2)
        planar = optimize_static(grid)
        assert planar["entscheidung"] == "optimiert", planar
        for loop in grid.data.loops:
            v = grid.data.vertices[loop.vertex_index]
            assert (grid.data.uv_layers.active.uv[loop.index].vector -
                    Vector(((v.co.x+1)/2, (v.co.y+1)/2))).length < 1e-6
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=2)
        authored = bpy.context.object
        mesh = authored.data
        mesh.normals_split_custom_set([(.6,0,.8) if mesh.vertices[c.vertex_index].co.length < .2
                                       else (0,0,1) for c in mesh.loops])
        assert optimize_static(authored)["entscheidung"] == "ecknormalen_erhalten"
        assert authored.data == mesh and max(c.vector.x for c in mesh.corner_normals) > .59
        print("Preserved non-affine image placement and individually authored shading normals.")


def main():
    from studio import blender
    def internal(action, file=None, new_path=None):
        args = [blender(), "--background", "--factory-startup", "--disable-autoexec", "-t", "2"]
        if file:
            args.append(str(file))
        subprocess.run([*args, "--python-exit-code", "1", "--python", __file__, "--", action,
                        *([str(new_path)] if new_path else [])], check=True)

    def model(root, cmd, name, plan, source=None):
        recipe = root/(name+".json")
        recipe.write_text(json.dumps(plan), encoding="utf8")
        output = root/name
        subprocess.run([sys.executable, str(SCRIPTS/"model_builder.py"), cmd,
                        *([str(source)] if source else []), str(recipe), str(output)], check=True)
        report = json.loads((output/"findings.json").read_text(encoding="utf8"))
        assert report["bestanden"]
        return output/"model.blend", report["topologie"]

    def square(name, radius, heights):
        return dict(name=name, kontur=[[-radius,-radius],[radius,-radius],[radius,radius],[-radius,radius]],
                    ringe=[{"z":z} for z in heights])

    internal("protected")
    internal("world_offset")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        circle = [[math.cos(math.tau*j/48), math.sin(math.tau*j/48)] for j in range(48)]
        profile = [(0,.6), (.1,.65), (.2,.7), (.4,.8), (.55,.7), (.7,.6), (.8,.6)]
        def revolved(name, rows):
            return dict(name=name, kontur=circle,
                        ringe=[dict(z=z, faktor=[r,r]) for z,r in rows])
        outside = revolved("Vessel", profile)
        cavity = revolved("Cavity", [(.1,.52),(.42,.72),(.55,.62),(.7,.52),(.9,.52)])
        cavity["operation"] = "abziehen"
        _, vessel = model(root,"querschnitte","vessel",{"name":"Vessel", "teile":[outside,cavity]})
        assert any(c["verfahren"]=="COLLAPSE" for c in vessel["kandidaten"]), vessel
        assert vessel["entscheidung"]=="optimiert" and vessel["dreiecke_nach"]<vessel["dreiecke_vor"], vessel
        assert all(vessel[k] <= lim for k,lim in vessel["toleranzen"].items())
        hole = square("Bore",.25,[-.2,1.2])
        hole["operation"] = "abziehen"
        case, plate = model(root,"querschnitte","frame",{"name":"Frame","fase":.01,
                            "teile":[square("Frame",1,[0,.2,.4,.6,.8,1]),hole]})
        internal("check_hole",case)
        assert plate["dreiecke_nach"] < plate["dreiecke_vor"], plate
        source = root/"rig.blend"
        internal("rig",new_path=source)
        cloth, deform = model(root,"falten","garment",dict(objekt="Garment", gruppe="Bend", name="Folds",
                               wellenlaenge_m=.51, amplitude_m=.02, verlauf=[0,1,0], hub=[0,0,1],
                               pruefframes=[1,9]),source)
        assert deform["entscheidung"]=="schleifen_erhalten" and deform["formschluessel"]==3, deform
        assert [pose["frame"] for pose in deform["posen"]] == [1,9]
        assert deform["posen"][0]["grenzen_m"] != deform["posen"][1]["grenzen_m"]
        internal("check_rig",cloth)
        print("Vessel and bore plate before/after triangles:", [(r["dreiecke_vor"],r["dreiecke_nach"])
              for r in (vessel,plate)], "posed cloth:", deform["dreiecke_nach"], flush=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        blender_fixture(sys.argv[sys.argv.index("--")+1])
    else:
        main()
