from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_render_blueprint_uses_streamlit_health_endpoint_and_persistent_disk():
    blueprint = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "runtime: python" in blueprint
    assert "streamlit run app.py" in blueprint
    assert "healthCheckPath: /_stcore/health" in blueprint
    assert "mountPath: /var/data" in blueprint
    assert "value: /var/data/aeropulse.sqlite3" in blueprint
    assert "sizeGB: 1" in blueprint


def test_render_blueprint_does_not_contain_real_secrets():
    blueprint = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "key: OPENAQ_API_KEY\n        sync: false" in blueprint
    assert "key: AEROPULSE_DIAGNOSTICS_TOKEN\n        sync: false" in blueprint
    assert "your_real_key" not in blueprint


def test_python_runtime_is_declared():
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.11.11"


def test_deployment_guide_warns_about_sqlite_single_instance_and_backup():
    guide = (ROOT / "docs" / "RENDER_DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "single web-service instance" in guide
    assert "back up/export" in guide
    assert "multi-instance" in guide
