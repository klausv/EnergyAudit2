"""
Export building geometry to multiple formats.
"""

import json
import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from honeybee.model import Model


def export_obj(model: Model, filepath: str):
    """Export to OBJ format (Wavefront)."""
    vertices = []
    faces = []
    vertex_offset = 1  # OBJ is 1-indexed

    for room in model.rooms:
        for face in room.faces:
            # Get face vertices
            face_indices = []
            for vertex in face.geometry.boundary:
                vertices.append(f"v {vertex.x} {vertex.y} {vertex.z}")
                face_indices.append(vertex_offset)
                vertex_offset += 1

            # Create face (OBJ uses 1-based indexing)
            faces.append("f " + " ".join(str(i) for i in face_indices))

    with open(filepath, 'w') as f:
        f.write("# Industrial Building - Energy Audit Model\n")
        f.write(f"# Rooms: {len(model.rooms)}\n\n")
        f.write("\n".join(vertices))
        f.write("\n\n")
        f.write("\n".join(faces))

    print(f"✓ OBJ exported: {filepath}")
    print(f"  Vertices: {len(vertices)}, Faces: {len(faces)}")


def export_dxf(model: Model, filepath: str):
    """Export to DXF format (AutoCAD)."""
    # Simple DXF with 3DFACE entities
    lines = [
        "0", "SECTION",
        "2", "ENTITIES"
    ]

    for room in model.rooms:
        for face in room.faces:
            pts = list(face.geometry.boundary)

            # DXF 3DFACE needs exactly 4 points (repeat last if 3)
            while len(pts) < 4:
                pts.append(pts[-1])

            # Only use first 4 points for 3DFACE
            pts = pts[:4]

            lines.extend([
                "0", "3DFACE",
                "8", room.identifier,  # Layer name
            ])

            # Add 4 corner points (10-13, 20-23, 30-33)
            for i, pt in enumerate(pts):
                lines.extend([
                    f"{10 + i}", str(pt.x),
                    f"{20 + i}", str(pt.y),
                    f"{30 + i}", str(pt.z),
                ])

    lines.extend([
        "0", "ENDSEC",
        "0", "EOF"
    ])

    with open(filepath, 'w') as f:
        f.write("\n".join(lines))

    print(f"✓ DXF exported: {filepath}")


def export_ply(model: Model, filepath: str):
    """Export to PLY format (Stanford polygon)."""
    all_vertices = []
    all_faces = []
    vertex_offset = 0

    for room in model.rooms:
        for face in room.faces:
            face_indices = []
            for vertex in face.geometry.boundary:
                all_vertices.append((vertex.x, vertex.y, vertex.z))
                face_indices.append(vertex_offset)
                vertex_offset += 1
            all_faces.append(face_indices)

    with open(filepath, 'w') as f:
        # PLY header
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write(f"element vertex {len(all_vertices)}\n")
        f.write("property float x\n")
        f.write("property float y\n")
        f.write("property float z\n")
        f.write(f"element face {len(all_faces)}\n")
        f.write("property list uchar int vertex_indices\n")
        f.write("end_header\n")

        # Vertices
        for v in all_vertices:
            f.write(f"{v[0]} {v[1]} {v[2]}\n")

        # Faces
        for face_idx in all_faces:
            f.write(f"{len(face_idx)} " + " ".join(str(i) for i in face_idx) + "\n")

    print(f"✓ PLY exported: {filepath}")
    print(f"  Vertices: {len(all_vertices)}, Faces: {len(all_faces)}")


def main():
    # Load HBJSON
    hbjson_path = Path(__file__).parent.parent / "output" / "industrial_building.hbjson"

    if not hbjson_path.exists():
        print(f"Error: {hbjson_path} not found")
        return

    with open(hbjson_path, 'r') as f:
        data = json.load(f)

    model = Model.from_dict(data)

    output_dir = Path(__file__).parent.parent / "output"

    # Export to multiple formats
    export_obj(model, str(output_dir / "industrial_building.obj"))
    export_dxf(model, str(output_dir / "industrial_building.dxf"))
    export_ply(model, str(output_dir / "industrial_building.ply"))

    print(f"\n📁 All exports in: {output_dir}")


if __name__ == "__main__":
    main()
