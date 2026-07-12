bl_info = {
    "name": "Notee",
    "author": "volumorph",
    "version": (1, 0, 0),
    "blender": (5, 2, 0),
    "category": "Object",
    "location": "View3D > Sidebar > Notee",
}

import bpy
import re
from bpy.types import Panel, Operator, PropertyGroup
from bpy.props import StringProperty, EnumProperty, PointerProperty


STATUSES = ["TODO", "PROGRESS", "DONE"]
VALID_TYPES = {"MESH", "CAMERA", "LIGHT", "CURVE"}


# =========================================================
# HELPERS
# =========================================================

def status_icon(status):
    return {
        "TODO": "RADIOBUT_OFF",
        "PROGRESS": "SORTTIME",
        "DONE": "CHECKMARK",
    }.get(status, "RADIOBUT_OFF")


def type_icon(obj):
    return {
        "MESH": "MESH_DATA",
        "CAMERA": "CAMERA_DATA",
        "LIGHT": "LIGHT_DATA",
        "CURVE": "CURVE_DATA",
    }.get(obj.type, "OBJECT_DATA")


def clean_name(name: str) -> str:
    return re.sub(r"\.\d+$", "", name)


def note_title(obj):
    return f"NOTE - {clean_name(obj.name)}"


def get_text(obj):
    text = obj.get("at_text")
    if isinstance(text, bpy.types.Text) and text.name in bpy.data.texts:
        return text
    return None


def ensure_text(obj):
    text = obj.get("at_text")

    if isinstance(text, bpy.types.Text) and text.name in bpy.data.texts:
        return text

    new_text = bpy.data.texts.new(note_title(obj))
    new_text.write("New note")

    new_text["at_managed"] = True
    obj["at_text"] = new_text
    return new_text


def status_counts(tasks):
    todo = sum(1 for o in tasks if o.get("asset_status") == "TODO")
    prog = sum(1 for o in tasks if o.get("asset_status") == "PROGRESS")
    done = sum(1 for o in tasks if o.get("asset_status") == "DONE")
    return todo, prog, done


# =========================================================
# SETTINGS
# =========================================================

class NoteeScene(PropertyGroup):
    filter_status: EnumProperty(
        name="Filter status",
        items=[
            ("ALL", "All", ""),
            ("TODO", "To Do", ""),
            ("PROGRESS", "In Progress", ""),
            ("DONE", "Done", ""),
        ],
        default="ALL",
    )

    filter_type: EnumProperty(
        name="Filter type",
        items=[
            ("ALL", "All Types", ""),
            ("MESH", "Mesh", ""),
            ("CAMERA", "Camera", ""),
            ("LIGHT", "Light", ""),
            ("CURVE", "Curve", ""),
        ],
        default="ALL",
    )


# =========================================================
# OPERATORS
# =========================================================

class NOTEE_OT_create_note(Operator):
    bl_idname = "notee.create_note"
    bl_label = "Create Note"

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            return {"CANCELLED"}

        ensure_text(obj)
        obj["asset_status"] = "TODO"
        return {"FINISHED"}


class NOTEE_OT_open_text(Operator):
    bl_idname = "notee.open_text"
    bl_label = "Open Note"

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            return {"CANCELLED"}

        text = ensure_text(obj)

        for area in context.screen.areas:
            if area.type == "TEXT_EDITOR":
                area.spaces.active.text = text
                break

        return {"FINISHED"}


class NOTEE_OT_select(Operator):
    bl_idname = "notee.select"
    bl_label = "Select"

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            return {"CANCELLED"}

        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class NOTEE_OT_delete(Operator):
    bl_idname = "notee.delete"
    bl_label = "Delete Note"

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            return {"CANCELLED"}

        text = obj.get("at_text")
        if isinstance(text, bpy.types.Text) and text.get("at_managed"):
            bpy.data.texts.remove(text)

        for k in list(obj.keys()):
            if k.startswith("at_") or k == "asset_status":
                obj.pop(k, None)

        return {"FINISHED"}


class NOTEE_OT_cycle_status(Operator):
    bl_idname = "notee.cycle_status"
    bl_label = "Cycle Status"

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            return {"CANCELLED"}

        cur = obj.get("asset_status", "TODO")
        if cur not in STATUSES:
            cur = "TODO"

        idx = STATUSES.index(cur)
        obj["asset_status"] = STATUSES[(idx + 1) % len(STATUSES)]
        return {"FINISHED"}


# =========================================================
# PANEL
# =========================================================

class NOTEE_PT_panel(Panel):
    bl_label = "Notee"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Notee"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        tracker = scene.notee

        obj = context.active_object

        box = layout.box()
        box.label(text="Active Object")

        if obj:
            has_note = obj.get("at_text") is not None

            row = box.row()
            row.enabled = not has_note

            op = row.operator(
                "notee.create_note",
                text="Create Note",
                icon="ADD"
            )
            op.object_name = obj.name

        layout.separator()

        layout.prop(tracker, "filter_status")
        layout.prop(tracker, "filter_type")

        box = layout.box()
        box.label(text="Tasks")

        tasks = [
            o for o in bpy.data.objects
            if o.type in VALID_TYPES and o.get("at_text")
        ]

        if tracker.filter_type != "ALL":
            tasks = [o for o in tasks if o.type == tracker.filter_type]

        if tracker.filter_status != "ALL":
            tasks = [
                o for o in tasks
                if o.get("asset_status", "TODO") == tracker.filter_status
            ]

        for obj in tasks:
            row = box.row(align=True)

            op_sel = row.operator(
                "notee.select",
                text="",
                icon=type_icon(obj)
            )
            op_sel.object_name = obj.name

            row.label(text=obj.name)

            op_open = row.operator(
                "notee.open_text",
                text="",
                icon="TEXT"
            )
            op_open.object_name = obj.name

            text = get_text(obj)
            preview = ""
            if text:
                preview = text.as_string().split("\n")[0][:50]

            row.label(text=preview)

            status = obj.get("asset_status", "TODO")
            row.label(icon=status_icon(status))

            op_cycle = row.operator(
                "notee.cycle_status",
                text="",
                icon="FILE_REFRESH"
            )
            op_cycle.object_name = obj.name

            op_del = row.operator(
                "notee.delete",
                text="",
                icon="TRASH"
            )
            op_del.object_name = obj.name

        total = len(tasks)
        todo, prog, done = status_counts(tasks)

        layout.separator()

        row = layout.row(align=True)
        row.label(text=f"Tasks: {total}")

        sub = row.row(align=True)
        sub.label(icon=status_icon("TODO"))
        sub.label(text=str(todo))

        sub = row.row(align=True)
        sub.label(icon=status_icon("PROGRESS"))
        sub.label(text=str(prog))

        sub = row.row(align=True)
        sub.label(icon=status_icon("DONE"))
        sub.label(text=str(done))


# =========================================================
# REGISTER
# =========================================================

classes = (
    NoteeScene,
    NOTEE_OT_create_note,
    NOTEE_OT_open_text,
    NOTEE_OT_select,
    NOTEE_OT_delete,
    NOTEE_OT_cycle_status,
    NOTEE_PT_panel,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)

    bpy.types.Scene.notee = PointerProperty(type=NoteeScene)


def unregister():
    del bpy.types.Scene.notee

    for c in reversed(classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()