"""
AEROPULSE AI — Unified AI Intelligence Center.
Phase 8A–8F features remain inside this single primary navigation page.
"""
import ast
from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="AI Intelligence | AEROPULSE AI",
    page_icon="🤖",
    layout="wide",
)

st.title("AI Intelligence Center")
st.caption(
    "Explainable pollution intelligence, multi-day forecasts, anomaly analysis, "
    "evidence-based alerts and decision support."
)
st.info(
    "All AI capabilities are organized here. The five primary sidebar sections "
    "remain unchanged; no additional primary navigation pages are created."
)

BASE_DIR = Path(__file__).resolve().parent

AI_MODULES = {
    "AI Intelligence Overview": {"file": "15_AI_Intelligence_Overview.py", "icon": "🧭"},
    "AI Forecasting": {"file": "05_AI_Prediction.py", "icon": "📈"},
    "Pollution Intelligence": {"file": "14_Pollution_Intelligence.py", "icon": "📍"},
    "Anomaly Intelligence": {"file": "16_Anomaly_Intelligence.py", "icon": "🔎"},
    "Intelligent Alerts": {"file": "17_Intelligent_Alerts.py", "icon": "🔔"},
    "Decision Support": {"file": "18_Decision_Support.py", "icon": "🧠"},
}


class EmbeddedPageStop(Exception):
    """Stop only the currently embedded AI module."""


class PageTransformer(ast.NodeTransformer):
    def visit_Expr(self, node):
        self.generic_visit(node)
        value = node.value
        if not isinstance(value, ast.Call):
            return node
        function = value.func
        if (
            isinstance(function, ast.Attribute)
            and isinstance(function.value, ast.Name)
            and function.value.id == "st"
        ):
            if function.attr == "set_page_config":
                return None
            if function.attr == "stop":
                return ast.copy_location(
                    ast.Raise(
                        exc=ast.Call(
                            func=ast.Name(id="EmbeddedPageStop", ctx=ast.Load()),
                            args=[],
                            keywords=[],
                        ),
                        cause=None,
                    ),
                    node,
                )
        return node


def run_ai_module(filename):
    page_path = BASE_DIR / filename
    if not page_path.is_file():
        st.error(f"AI module not found: {filename}")
        return
    try:
        source = page_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(page_path))
        tree = PageTransformer().visit(tree)
        ast.fix_missing_locations(tree)
        code = compile(tree, str(page_path), "exec")
        namespace = {
            "__name__": f"_aeropulse_ai_{page_path.stem}",
            "__file__": str(page_path),
            "EmbeddedPageStop": EmbeddedPageStop,
        }
        exec(code, namespace)
    except EmbeddedPageStop:
        return
    except Exception as error:
        st.error(f"Unable to load {filename}: {error}")
        st.exception(error)


st.divider()
selected_module = st.radio(
    "AI Intelligence Sections",
    options=list(AI_MODULES.keys()),
    format_func=lambda name: f"{AI_MODULES[name]['icon']}  {name}",
    horizontal=True,
    label_visibility="collapsed",
    key="ai_intelligence_selected_module",
)
st.divider()

module = AI_MODULES[selected_module]
st.subheader(f"{module['icon']} {selected_module}")
run_ai_module(module["file"])

st.divider()
st.caption("AEROPULSE AI | Phase 8 | Unified AI Intelligence Center")
