from nexpip.installer.markers import metadata_files


def test_requested_package_gets_both_markers():
    files = metadata_files(True)
    assert files["INSTALLER"] == b"nexpip\n"
    assert files["REQUESTED"] == b""
    assert files["NEXPIP_REASON"] == b"requested\n"


def test_dependency_gets_reason_only():
    files = metadata_files(False)
    assert files["NEXPIP_REASON"] == b"dependency\n"
    assert "REQUESTED" not in files


def test_unknown_reason_writes_no_marker():
    assert metadata_files(None) == {"INSTALLER": b"nexpip\n"}
