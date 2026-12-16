"""Behavioral tests for local YAML Schema Parser & 3NF Grounding (alias=yaml-schema-grounding)."""

import json
from pathlib import Path

import pytest

AGENT_NB = Path(__file__).resolve().parents[2] / "agent" / "dbx_vibe_modelling_agent.ipynb"


def _load_agent_helpers():
    nb = json.loads(AGENT_NB.read_text(encoding="utf-8"))
    ns = {}
    for cell in nb["cells"]:
        src = "".join(cell.get("source", []))
        if "def _load_yaml_source_of_truth(" in src:
            start = src.index("# --- YAML Source-of-Truth Local Parser & 3NF Grounding")
            end = src.index("def _compute_dry_run(")
            exec(compile(src[start:end], str(AGENT_NB), "exec"), ns)
            break
    assert "_load_yaml_source_of_truth" in ns
    return ns, nb


def test_only_yaml_widget_registered_and_bronze_removed():
    nb = json.loads(AGENT_NB.read_text(encoding="utf-8"))
    src = "\n".join("".join(c.get("source", [])) for c in nb["cells"])
    assert 'dbutils.widgets.text("yaml_path"' in src
    assert 'dbutils.widgets.text("bronze_data"' not in src
    assert '"context_file", "yaml_path", "naming_convention"' in src
    assert 'w_yaml_path = _safe_widget("yaml_path")' in src
    assert "w_yaml_path = _sub_biz(w_yaml_path)" in src
    assert "alias=yaml-schema-grounding" in src
    assert '"yaml_grounding": _grounding_block' in src
    assert 'grounding = str((widgets_values or {}).get("yaml_grounding") or "").strip()' in src


def test_parse_swagger_openapi_strips_examples_and_pretags_3nf(tmp_path):
    ns, _ = _load_agent_helpers()
    yml = tmp_path / "sample_swagger.yaml"
    yml.write_text(
        """
swagger: '2.0'
info:
  title: Sample Airline Feed
host: secret.internal.airline.com
paths:
  /feed:
    post:
      summary: Not a real API
definitions:
  Errors:
    type: object
    properties:
      code:
        type: string
  Relationship:
    type: object
    properties:
      type:
        type: string
      id:
        type: string
      href:
        type: string
  PointOfSale:
    type: object
    properties:
      officeId:
        type: string
        example: SECRET_OFFICE_123
      iataNumber:
        type: string
  Coupon:
    type: object
    required: [id]
    properties:
      id:
        type: string
      pos:
        $ref: '#/definitions/PointOfSale'
  Ticket:
    type: object
    required: [id]
    properties:
      id:
        type: string
      issuanceDate:
        type: string
        format: date
      pos:
        $ref: '#/definitions/PointOfSale'
      coupons:
        type: array
        items:
          $ref: '#/definitions/Coupon'
      pnrRef:
        $ref: '#/definitions/Relationship'
      _corrupt_records:
        type: string
    example:
      id: '1721234567890-2018-05-15'
""",
        encoding="utf-8",
    )
    spec = ns["_load_yaml_source_of_truth"](str(yml))
    assert spec["format"] == "swagger_2.0"
    assert "PointOfSale" in spec["shared_entities"]
    assert "Ticket.coupons->Coupon" in spec["child_1n_relations"]
    assert "Ticket.pnrRef->Relationship" in spec["fk_references"]
    ent_names = [e["name"] for e in spec["entities"]]
    assert "Errors" not in ent_names
    assert "Relationship" not in ent_names
    assert "Ticket" in ent_names and "Coupon" in ent_names and "PointOfSale" in ent_names

    prompt = ns["_build_yaml_grounding_prompt"](spec)
    assert "WIDGET PRIORITY (#1)" in prompt
    assert "YAML SOURCE OF TRUTH (#2)" in prompt
    assert "SHARED 3NF ENTITIES" in prompt
    assert "1:N CHILD ENTITY CANDIDATES" in prompt
    # Zero raw example/host/corrupt-field leakage
    assert "SECRET_OFFICE_123" not in prompt
    assert "secret.internal.airline.com" not in prompt
    assert "1721234567890" not in prompt
    assert "_corrupt_records" not in prompt


def test_load_custom_yaml_and_convention_overrides(tmp_path):
    ns, _ = _load_agent_helpers()
    yml = tmp_path / "seed.yml"
    yml.write_text(
        """
customer: meridian
domains:
  - sales_order
naming_convention: camelCase
primary_key_suffix: _key
entities:
  - name: sales_order
    domain: sales_order
    columns:
      - name: order_id
        type: BIGINT
        primary_key: true
metrics:
  - gross_order_value
""",
        encoding="utf-8",
    )
    spec = ns["_load_yaml_source_of_truth"](str(yml))
    assert spec["format"] == "custom_yaml"
    assert spec["domains"] == ["sales_order"]
    widget_convs = {
        "data_asset_naming_convention": "snake_case",
        "primary_key_suffix": "_pk",
    }
    applied = ns["_apply_yaml_convention_overrides"](widget_convs, spec["conventions"])
    assert widget_convs["data_asset_naming_convention"] == "camelCase"
    assert widget_convs["primary_key_suffix"] == "_pk"
    assert "primary_key_suffix=_key" not in applied


def test_sa_3nf_deterministic_gate_executes_on_fixture():
    """Execute the actual sa-3nf-deterministic-gate block from run_metamodel_static_analysis on a fixture."""
    import logging
    import re as _re
    import textwrap

    nb = json.loads(AGENT_NB.read_text(encoding="utf-8"))
    block = None
    for cell in nb["cells"]:
        src = "".join(cell.get("source", []))
        if "alias=sa-3nf-deterministic-gate" in src:
            start = src.index("    # Deterministic 1NF repeating-group & 3NF transitive-dependency")
            end = src.index("alias=sa-3nf-deterministic-gate\")\n", start) + len("alias=sa-3nf-deterministic-gate\")\n")
            block = textwrap.dedent(src[start:end])
            break
    assert block is not None

    issues = []
    products_by_domain = {"sales": [{"product": "sales_order"}, {"product": "clean_item"}]}
    attrs_by_product = {
        ("sales", "sales_order"): [
            {"attribute": "order_id", "is_primary_key": True, "foreign_key_to": ""},
            {"attribute": "phone_1", "is_primary_key": False, "foreign_key_to": ""},
            {"attribute": "phone_2", "is_primary_key": False, "foreign_key_to": ""},
            {"attribute": "customer_name", "is_primary_key": False, "foreign_key_to": ""},
            {"attribute": "customer_email", "is_primary_key": False, "foreign_key_to": ""},
        ],
        ("sales", "clean_item"): [
            {"attribute": "item_id", "is_primary_key": True, "foreign_key_to": ""},
            {"attribute": "item_name", "is_primary_key": False, "foreign_key_to": ""},
            {"attribute": "item_code", "is_primary_key": False, "foreign_key_to": ""},
        ],
    }
    ns = {"re": _re, "issues": issues, "products_by_domain": products_by_domain, "attrs_by_product": attrs_by_product, "logger": logging.getLogger("test_3nf")}
    exec(compile(block, str(AGENT_NB), "exec"), ns)

    cats = [(i["category"], i["details"]["product"]) for i in issues]
    assert ("repeating_group_1nf", "sales_order") in cats
    assert ("transitive_3nf_violation", "sales_order") in cats
    assert all(prod != "clean_item" for _, prod in cats)


def test_n3_fk_type_match_executes_with_mock_ai_agent():
    """Execute the actual normalize_to_3nf branch with a mocked AIAgent and verify PK/FK types match."""
    import logging
    import textwrap

    nb = json.loads(AGENT_NB.read_text(encoding="utf-8"))
    block = None
    for cell in nb["cells"]:
        src = "".join(cell.get("source", []))
        if "alias=n3-fk-type-match" in src:
            start = src.index("    if 'normalize_to_3nf' in queued_generation_ops:")
            end = src.index("        results['operations_executed'].append('normalize_to_3nf')\n", start) + len(
                "        results['operations_executed'].append('normalize_to_3nf')\n"
            )
            block = textwrap.dedent(src[start:end])
            break
    assert block is not None

    class _MockAI:
        def _call_ai_query(self, **kwargs):
            return json.dumps({
                "violations": [{
                    "source_domain": "sales",
                    "source_product": "sales_order",
                    "violation_type": "transitive_dependency",
                    "columns_to_extract": ["customer_name", "customer_email"],
                    "new_table_name": "customer",
                    "determinant_column": "customer_name",
                }]
            })

    class _FakeNaming:
        def __init__(self, config=None): self.config = config
        def fk_column(self, target): return f"{target}_id"

    products_data = [{"domain": "sales", "product": "sales_order"}]
    attributes_data = [
        {"domain": "sales", "product": "sales_order", "attribute": "order_id", "type": "BIGINT", "is_primary_key": True, "foreign_key_to": ""},
        {"domain": "sales", "product": "sales_order", "attribute": "customer_name", "type": "STRING", "is_primary_key": False, "foreign_key_to": ""},
        {"domain": "sales", "product": "sales_order", "attribute": "customer_email", "type": "STRING", "is_primary_key": False, "foreign_key_to": ""},
    ]
    results = {"operations_executed": []}
    config = {"MODEL_CONVENTIONS": {"table_id_type": "BIGINT", "data_asset_naming_convention": "snake_case"}, "MODEL_SCOPE": "MVM"}

    ns = {
        "json": json, "logger": logging.getLogger("test_n3"), "_log_banner": lambda lg, msg: None,
        "queued_generation_ops": {"normalize_to_3nf": {"scope_filter": "*"}},
        "widgets_values": {"ai_agent": _MockAI(), "business_name": "meridian", "current_version": "1"},
        "products_data": products_data, "attributes_data": attributes_data, "dynamically_created_attributes": [],
        "results": results, "config": config, "PROMPT_TEMPLATES": {"QA_NORMALIZE_3NF_PROMPT": "{table_descriptions}"},
        "QA_NORMALIZE_3NF_SCHEMA": {}, "_vibe_matches_glob": lambda a, b: True,
        "_v466_coerce_llm_obj": lambda obj, site="": obj, "_coerce_list_of_dicts": lambda lst: lst,
        "get_pk_suffix": lambda cfg: "_id", "apply_convention": lambda name, conv: name,
        "make_product_dict": lambda biz, dom, prod, **kw: {"domain": dom, "product": prod, **kw},
        "safe_add_product": lambda plist, p, lg: plist.append(p),
        "make_attribute_dict": lambda biz, dom, prod, attr, **kw: {"domain": dom, "product": prod, "attribute": attr, "type": kw.get("attr_type"), **kw},
        "NamingConvention": _FakeNaming,
    }
    exec(compile(block, str(AGENT_NB), "exec"), ns)

    pk_attrs = [a for a in attributes_data if a["product"] == "customer" and a.get("is_primary_key")]
    fk_attrs = [a for a in attributes_data if a["product"] == "sales_order" and a.get("foreign_key_to")]
    assert len(pk_attrs) == 1 and pk_attrs[0]["type"] == "BIGINT"
    assert len(fk_attrs) == 1 and fk_attrs[0]["type"] == "BIGINT"
