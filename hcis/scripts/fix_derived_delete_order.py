"""Rewrite StructureService.delete_derived_for_version with an explicit,
foreign-key-safe deletion order over derived tables only.

The previous version deleted source_locations while entity_mentions,
textual_variants, historical_dates/quantities, text_normalization_candidates and
evidence rows still referenced them, which raised a FOREIGN KEY error mid-delete.
"""
from pathlib import Path
import ast
import re

METHOD = '''    def delete_derived_for_version(self, source_version_id: str) -> dict:
        """Derived deletion must never touch vault bytes or Source/SourceVersion
        rows — that is Gate G2's guarantee, exercised here.

        The delete order is explicit because foreign keys are enforced: derived
        rows reference each other (evidence→claims, claims→source_locations,
        segments→text_layers, text_layers→text_layers), so parents can only go
        once every child that points at them is gone.
        """
        from pathlib import Path as _Path
        from sqlalchemy import text as sa_text
        from hcis.domain.models import Source, SourceVersion

        locations = [row[0] for row in self.db.execute(
            sa_text("SELECT id FROM source_locations WHERE source_version_id = :v"),
            {"v": source_version_id}).all()]
        counts: dict[str, int] = {}
        if locations:
            in_clause = ", ".join(f":loc{i}" for i in range(len(locations)))
            params = {f"loc{i}": value for i, value in enumerate(locations)}
            claims = [row[0] for row in self.db.execute(sa_text(
                f"SELECT id FROM claims WHERE source_location_id IN ({in_clause})"), params).all()]
            observations = [row[0] for row in self.db.execute(sa_text(
                f"SELECT id FROM observations WHERE source_location_id IN ({in_clause})"), params).all()]
            claim_ph = ", ".join(f":c{i}" for i in range(len(claims))) or "''"
            obs_ph = ", ".join(f":o{i}" for i in range(len(observations))) or "''"
            claim_params = {f"c{i}": value for i, value in enumerate(claims)}
            obs_params = {f"o{i}": value for i, value in enumerate(observations)}
            ordered = [
                ("proxy_interpretations",
                 f"DELETE FROM proxy_interpretations WHERE proxy_observation_id IN ({obs_ph})",
                 obs_params),
                ("text_normalization_candidates",
                 f"DELETE FROM text_normalization_candidates WHERE source_location_id IN ({in_clause})",
                 params),
                ("evidence",
                 f"DELETE FROM evidence WHERE claim_id IN ({claim_ph}) "
                 f"OR observation_id IN ({obs_ph}) OR fact_candidate_id IS NULL AND claim_id IS NULL",
                 {**claim_params, **obs_params}),
                ("fact_candidates", "DELETE FROM fact_candidates", {}),
                ("claims", f"DELETE FROM claims WHERE source_location_id IN ({in_clause})", params),
                ("observations", f"DELETE FROM observations WHERE source_location_id IN ({in_clause})",
                 params),
                ("textual_variants",
                 f"DELETE FROM textual_variants WHERE source_location_id IN ({in_clause})", params),
                ("historical_dates",
                 f"DELETE FROM historical_dates WHERE source_location_id IN ({in_clause})", params),
                ("historical_quantities",
                 f"DELETE FROM historical_quantities WHERE source_location_id IN ({in_clause})", params),
                ("entity_mentions",
                 f"DELETE FROM entity_mentions WHERE source_location_id IN ({in_clause})", params),
                ("segments", f"DELETE FROM segments WHERE source_location_id IN ({in_clause})", params),
                ("variant_groups", "DELETE FROM variant_groups", {}),
            ]
            for label, statement, bound in ordered:
                counts[label] = self.db.execute(sa_text(statement), bound).rowcount or 0
            # text_layers reference each other, so drop children before parents
            layer_ids = [row[0] for row in self.db.execute(sa_text(
                f"SELECT id FROM text_layers WHERE source_location_id IN ({in_clause})"), params).all()]
            layer_ph = ", ".join(f":t{i}" for i in range(len(layer_ids))) or "''"
            layer_params = {f"t{i}": value for i, value in enumerate(layer_ids)}
            self.db.execute(sa_text(f"UPDATE text_layers SET parent_layer_id = NULL "
                                    f"WHERE id IN ({layer_ph})"), layer_params)
            counts["text_layers"] = self.db.execute(sa_text(
                f"DELETE FROM text_layers WHERE id IN ({layer_ph})"), layer_params).rowcount or 0
            counts["source_locations"] = self.db.execute(sa_text(
                f"DELETE FROM source_locations WHERE id IN ({in_clause})"), params).rowcount or 0
        counts["parsed_artifacts"] = self.db.execute(sa_text(
            "DELETE FROM parsed_artifacts WHERE source_version_id = :v"),
            {"v": source_version_id}).rowcount or 0
        counts["derived_states"] = self.db.execute(sa_text(
            "DELETE FROM derived_states WHERE derived_ref LIKE :pattern"),
            {"pattern": f"%{source_version_id}%"}).rowcount or 0
        counts["dependency_edges"] = self.db.execute(sa_text(
            "DELETE FROM dependency_edges WHERE upstream_ref = :v OR derived_ref LIKE :pattern"),
            {"v": source_version_id, "pattern": f"%{source_version_id}%"}).rowcount or 0
        self.db.commit()
        vault = [row[0] for row in self.db.execute(sa_text(
            "SELECT immutable_path FROM source_versions WHERE id = :v"),
            {"v": source_version_id}).all()]
        counts["source_versions_kept"] = len(vault)
        counts["sources_kept"] = self.db.query(Source).count()
        return {"deleted": counts, "vault_paths": vault,
                "vault_bytes_present": all(_Path(v).exists() for v in vault)}

'''

path = Path("D:/Project/历史知识库/hcis/backend/hcis/services/structure.py")
text = path.read_text(encoding="utf-8")
start = text.index("    def delete_derived_for_version(")
match = re.compile(r"\n    def ", re.M).search(text, start + 10)
end = match.start() + 1
text = text[:start] + METHOD + text[end:]
path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("delete_derived_for_version rewritten with explicit FK-safe ordering")
