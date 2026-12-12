
"""
AEROPULSE AI — Unified AI Intelligence Center
Phase 6A: AI navigation consolidation.
"""

import ast
from pathlib import Path

import streamlit as st


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="AI Intelligence | AEROPULSE AI",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 AI Intelligence Center")

st.caption(
    "Explore pollution forecasting, CPCB AQI classification, "
    "statistical anomaly detection, persistent alerts and "
    "temporal pollution spike analysis."
)

st.info(
    "All analyses use the existing AEROPULSE AI processing "
    "modules and their established data sources."
)


# --------------------------------------------------
# ORIGINAL AI PAGE LOCATIONS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

AI_MODULES = {
    "AI Predictions": {
        "file": "05_AI_Prediction.py",
        "icon": "🤖",
    },
    "AQI Classification": {
        "file": "10_AQI_Classification.py",
        "icon": "🌡️",
    },
    "Anomaly Detection": {
        "file": "06_Anomaly_Detection.py",
        "icon": "🚨",
    },
    "Alert Center": {
        "file": "11_Anomaly_Alert_Center.py",
        "icon": "🔔",
    },
    "Temporal Spike Detection": {
        "file": "12_Temporal_Spike_Detection.py",
        "icon": "📈",
    },
}


# --------------------------------------------------
# EMBEDDED PAGE EXECUTION
# --------------------------------------------------

class EmbeddedPageStop(Exception):
    """Stops only the currently embedded AI module."""


class PageTransformer(ast.NodeTransformer):
    """
    Remove individual page configuration calls and
    make st.stop() stop only the selected AI module.
    """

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

            # The main application configures the page.
            if function.attr == "set_page_config":
                return None

            # Stop only this embedded module.
            if function.attr == "stop":
                return ast.copy_location(
                    ast.Raise(
                        exc=ast.Call(
                            func=ast.Name(
                                id="EmbeddedPageStop",
                                ctx=ast.Load(),
                            ),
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

        st.error(
            f"AI module not found: {filename}"
        )

        return

    try:

        source = page_path.read_text(
            encoding="utf-8"
        )

        syntax_tree = ast.parse(
            source,
            filename=str(page_path),
        )

        syntax_tree = PageTransformer().visit(
            syntax_tree
        )

        ast.fix_missing_locations(
            syntax_tree
        )

        compiled_code = compile(
            syntax_tree,
            str(page_path),
            "exec",
        )

        module_namespace = {
            "__name__": f"_aeropulse_ai_{page_path.stem}",
            "__file__": str(page_path),
            "EmbeddedPageStop": EmbeddedPageStop,
        }

        exec(
            compiled_code,
            module_namespace,
        )

    except EmbeddedPageStop:
        # A data-unavailable condition stops this module,
        # not the complete AI Intelligence page.
        return

    except Exception as error:

        st.error(
            f"Unable to load {filename}: {error}"
        )

        st.exception(error)


# --------------------------------------------------
# AI FEATURE NAVIGATION
# --------------------------------------------------

st.divider()

selected_module = st.radio(
    "AI Intelligence Modules",
    options=list(AI_MODULES.keys()),
    format_func=lambda name: (
        f"{AI_MODULES[name]['icon']}  {name}"
    ),
    horizontal=True,
    label_visibility="collapsed",
    key="ai_intelligence_selected_module",
)

st.divider()


# --------------------------------------------------
# ACTIVE MODULE
# --------------------------------------------------

module = AI_MODULES[selected_module]

st.subheader(
    f"{module['icon']} {selected_module}"
)

run_ai_module(
    module["file"]
)


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AEROPULSE AI | Unified AI Intelligence Center | Phase 6A"
)
