from conftest import add_student


def upload(client, headers, student_id, content, name="photo.png", content_type="image/png"):
    return client.post(
        f"/students/{student_id}/files",
        files={"file": (name, content, content_type)},
        headers=headers,
    )


def test_upload_then_download_returns_the_same_bytes(client, admin, viewer, png, upload_dir):
    student = add_student(client, admin)

    response = upload(client, admin, student["id"], png)

    assert response.status_code == 201
    record = response.json()
    assert record["original_name"] == "photo.png"
    assert record["size_bytes"] == len(png)
    assert "stored_name" not in record  # the name on disk stays private
    assert len(list(upload_dir.iterdir())) == 1

    download = client.get(f"/students/{student['id']}/files/{record['id']}", headers=viewer)
    assert download.status_code == 200
    assert download.content == png
    assert download.headers["content-type"] == "image/png"
    assert 'filename="photo.png"' in download.headers["content-disposition"]


def test_a_text_file_is_415(client, admin):
    student = add_student(client, admin)

    response = upload(client, admin, student["id"], b"hello", "notes.txt", "text/plain")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_file_type"


def test_a_file_that_lies_about_its_type_is_415(client, admin, upload_dir):
    student = add_student(client, admin)

    response = upload(client, admin, student["id"], b"just text, not a png")

    assert response.status_code == 415
    assert list(upload_dir.iterdir()) == []  # nothing was written


def test_a_file_over_2_mb_is_413(client, admin):
    student = add_student(client, admin)
    too_big = b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024)

    response = upload(client, admin, student["id"], too_big)

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_a_viewer_cannot_upload(client, admin, viewer, png):
    student = add_student(client, admin)

    assert upload(client, viewer, student["id"], png).status_code == 403


def test_the_filename_is_cleaned(client, admin, png):
    student = add_student(client, admin)

    response = upload(client, admin, student["id"], png, name="../../evil/photo.png")

    assert response.json()["original_name"] == "photo.png"


def test_an_admin_can_delete_one_file_and_it_leaves_the_disk(client, admin, teacher, png, upload_dir):
    student = add_student(client, admin)
    record = upload(client, admin, student["id"], png).json()
    path = f"/students/{student['id']}/files/{record['id']}"

    assert client.delete(path, headers=teacher).status_code == 403
    assert client.delete(path, headers=admin).status_code == 204
    assert list(upload_dir.iterdir()) == []
    assert client.get(path, headers=admin).status_code == 404


def test_deleting_a_student_removes_its_files_from_disk(client, admin, png, upload_dir):
    student = add_student(client, admin)
    upload(client, admin, student["id"], png)
    upload(client, admin, student["id"], png)
    assert len(list(upload_dir.iterdir())) == 2

    client.delete(f"/students/{student['id']}", headers=admin)

    assert list(upload_dir.iterdir()) == []
