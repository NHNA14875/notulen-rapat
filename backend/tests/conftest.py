"""Setiap sesi test memakai folder data sementara, bukan data/ asli."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="notulen_test_")
os.environ["DATA_DIR"] = _tmp
