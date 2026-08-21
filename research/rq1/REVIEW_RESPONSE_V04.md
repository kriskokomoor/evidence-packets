# RQ1 review response v0.4 — final freeze-blocker remediation

Status: **BOTH FINAL-AUDIT FINDINGS REMEDIATED; NOT FROZEN**.

## Finding 1 — freeze verdict artifacts were not committed

The prior candidate named commit `691b46237f95766104d697a020052c8868552278`, but `FREEZE_CANDIDATE.json`, `FREEZE_GATE_VALIDATION.json`, and `git-state.json` were absent from that commit and remained untracked. The cleanliness record excluded the very files making the claim. This invalidated immutability and reproducibility.

Remediation uses two stages. Stage A commits all study-critical content and qualification inputs. Stage B contains exactly the three derived attestation files; its parent is the Stage A study-content commit. The attestation records Stage A, the scoped status and staged paths used to create Stage B, and the reproducible rule that the commit containing the attestation must have Stage A as parent and must change exactly those three paths. It does not attempt to embed its own recursively unknowable commit ID. The reviewer can retrieve both verdict files directly with `git show <attestation-commit>:<path>` and reproduce the parent/diff check.

## Finding 2 — accidental packet volume amplification

The audited representative artifacts were 643,276 bytes conventional versus 2,870,640 bytes packet, with provider input usage of 131,774 versus 742,457 tokens. The cause was repetition of `artifact_ref`, `source`, `media_type`, `captured_at`, and `native_name` on every one of approximately 8,000 manifest leaves.

The v0.4 serializer emits that invariant provenance once per artifact and nests deterministically ordered `{pointer, value}` facts beneath it. It neither embeds the native artifact nor drops, summarizes, selects, or reorders source information based on diagnostic behavior. The corrected preserved provider artifacts are 643,276 bytes conventional and 1,354,633 bytes packet. Provider input usage is 131,774 versus 269,148 tokens: the packet/conventional token ratio fell from 5.634 to 2.043, removing 63.75% of the former packet token volume. The file-size amplification fell from 4.463 to 2.106, removing 52.81% of the former packet artifact bytes.

The representative source datum and packet fact counts remain 8,023 before and after. Source-to-packet and packet-to-source coverage remain exactly 1.0. Across all regenerated qualification runs, leakage and equivalence validation pass. Relationship rules and evidence-reference scoring contracts are unchanged.

Mechanical provider qualification used one new matched pair from the same preserved execution. Both calls used the pinned model, low reasoning, absent temperature, no tools, `store=false`, fresh one-shot contexts, and the same prompt/schema. Provider/request IDs were distinct; conversation and previous-response values were null. Outputs are excluded from study data, and no comparative diagnostic quality was calculated or used.
