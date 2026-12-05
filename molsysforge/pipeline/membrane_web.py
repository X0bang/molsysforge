"""Drive Membrane Builder steps 2-6 through the website forms (``builder: web``).

Every step is one recorded form POST made through ``WebClient.submit_snapshot``,
whose exclusive intent file stops a second POST of the same step. Progress is
followed with GETs of the recovery page of the submitted step only: such a GET
moves the Job Retriever's recorded step, and later steps' pages render even
before they ran. A stage counts as done only when its own files are listed
(``membrane_steps.STAGE_FILES``) and the page offers the next stage's form. A
POST that the website answers with its ``doc=limited`` page is not assumed to
have run or to have been refused: the recovery page decides, once the job is
idle again.
"""

import json
import shlex
import time
from pathlib import Path

from molsysforge.remote import membrane_steps as steps
from molsysforge.remote.api import AuthError, SubmissionUnknown
from molsysforge.remote.web import soup_for, snapshot_error
from molsysforge.store.auth import ToolError, atomic_write
from molsysforge.store.layout import task_root


def _form(html):
    forms = [form for form in soup_for(html).find_all("form") if form.select_one('input[name="jobid"]')]
    return forms[0] if len(forms) == 1 else None


def _fields(stage, form, config, html=""):
    if stage == "orientation":
        return steps.orientation_fields(form, config["preparation"]["orientation"], config["membrane"].get("orientation"))
    if stage == "size":
        return steps.size_fields(form, config["membrane"])
    if stage == "components":
        return steps.component_fields(form, config["ions"], config["membrane"], steps.page_ion_catalog(html))
    if stage == "water_ions":
        return steps.water_ion_fields(form)
    if stage == "assemble":
        return steps.assemble_fields(form)
    if stage == "inputs":
        return steps.input_fields(form, config["simulation"])
    raise ToolError(f"Membrane Builder {stage} is not supported by the web builder yet.",
                    key="membrane.stage_unsupported", params={"stage": stage}, category="remote_contract")


def _resume_command(directory):
    return shlex.join(["molsysforge", "jobs", "resume", str(task_root(directory))])


class MembraneRun:
    """One task's walk through the Membrane Builder pages, saved in full-run.json."""

    def __init__(self, directory, manifest, web, save, *, progress=None):
        self.directory, self.manifest, self.web, self.save = Path(directory), manifest, web, save
        self.progress = progress
        self.root = self.directory / "membrane"
        self.record = manifest.setdefault("membrane_web", {"page": None, "submitted": None, "completed": []})

    # -- records ----------------------------------------------------------
    def _paths(self, stage):
        number = steps.STAGES.index(stage) + 1
        response = self.root / f"{number}-{stage}-response.html"
        return response, response.with_suffix(".intent.json")

    def _set(self, **values):
        self.record.update(values)
        self.save(self.directory, self.manifest)

    def _report(self, state, stage=None):
        self.manifest["state"] = state
        self.save(self.directory, self.manifest)
        if self.progress:
            self.progress({"state": state, "stage": stage, "job_id": self.manifest["source_job_id"],
                           "source_job_id": self.manifest["source_job_id"]})

    # -- steps ------------------------------------------------------------
    def advance(self, first_page, *, wait, interval, max_wait):
        """Submit each remaining step once; stop at the first form this version cannot fill."""
        self.root.mkdir(exist_ok=True)
        deadline = time.monotonic() + max_wait
        if self.record["page"] is None:
            self._set(page=str(first_page))
        while True:
            if "inputs" in self.record["completed"]:
                self._report("membrane_built", "inputs")
                return self.manifest
            if self.record["submitted"]:
                if not self._await(self.record["submitted"], wait=wait, interval=interval, deadline=deadline):
                    return self.manifest
                continue
            page_path = Path(self.record["page"])
            page_html = page_path.read_text(encoding="utf-8")
            form = _form(page_html)
            stage = steps.stage_of(form)
            if stage is None:
                self._report("membrane_unrecognized")
                raise snapshot_error(page_path, "web.no_form")
            if stage not in steps.STAGE_FILES:
                # A stage whose result files are not recorded cannot be confirmed.
                self._report("membrane_stage_pending", stage)
                raise ToolError(f"Membrane Builder {stage} is not supported by the web builder yet.",
                                key="membrane.stage_unsupported", params={"stage": stage},
                                category="remote_contract", next_step=_resume_command(self.directory))
            fields = _fields(stage, form, self.manifest["config"], page_html)
            if stage == "size" and self.manifest["config"]["membrane"].get("size") == "length":
                fields.update(self._calculate_size(form, fields))
            response, intent = self._paths(stage)
            if intent.exists():
                # An earlier attempt exists but was not recorded as submitted:
                # its outcome is unknown and only a recovery GET may settle it.
                self._set(submitted=stage)
                continue
            self._report(f"membrane_{stage}", stage)
            self._set(submitted=stage)
            try:
                result = self.web.submit_snapshot(page_path, response, fields)
            except SubmissionUnknown as exc:
                # No reply (step 6 routinely outlives the POST timeout). The step is
                # recorded as submitted and never posted again: the GETs of its
                # recovery page below decide whether it ran.
                self.record.setdefault("unanswered_posts", []).append(
                    {"stage": stage, "cause_category": exc.cause_category})
                self._set()
                continue
            if steps.is_limited(result.get("response_url")):
                continue  # The recovery page decides whether the step ran.
            html = response.read_text(encoding="utf-8")
            if not steps.is_running(html) and self._page(html, result.get("response_url"))["state"] == "error":
                # The step ran and CHARMM-GUI reported its failure (seen on
                # 2026-12-04: "The number of lipid is too small"). Its recovery
                # page later looks idle and unrun, but resubmitting the same
                # values would fail the same way: stop with the server's reason.
                self._set(submitted=None)
                self._report("membrane_failed", stage)
                raise self._failure(response, stage)
            if self._evidence(stage, html) == "done":
                self._complete(stage, response)
            # Otherwise the recovery page of this step decides.

    def _failure(self, snapshot, stage):
        """The website ran ``stage`` and reported its failure: name the step and CHARMM's own error."""
        errors = steps.charmm_errors(Path(snapshot).read_text(encoding="utf-8"))
        self._set(failure={"stage": stage, "charmm_errors": errors})
        error = snapshot_error(snapshot, "membrane.step_failed", stage=stage,
                               charmm="; ".join(errors) or "-")
        error.category = "remote_failure"
        return error

    def _calculate_size(self, form, fields):
        """Box-length mode: ask the page's size calculator for lipid counts, as the browser must.

        The calculator does not model anything, so a failed or interrupted call is
        simply repeated on resume; its answer is kept beside the step's records.
        """
        from molsysforge.remote.web import merged_form_data
        pairs = steps.size_calculation_pairs(merged_form_data(form, fields))
        try:
            response = self.web.request("POST", steps.SIZE_CALCULATOR, data=pairs)
        except SubmissionUnknown:
            raise ToolError(key="membrane.size_calculation", params={"reason": "no_reply"}, category="transient_network",
                            retryable=True, next_step=_resume_command(self.directory)) from None
        header = response.headers.get("X-JSON")
        message = steps.size_calculation_message(response.text) if header is not None else None
        atomic_write(self.root / f"size-calculation-{time.time_ns()}.json", json.dumps(
            {"status": response.status_code, "x_json": header, "message": message, "fields_sent": len(pairs)}, indent=2))
        if steps.is_limited(response.url) or header is None:
            raise ToolError(key="membrane.size_calculation", params={"reason": "no_answer"}, category="remote_busy",
                            retryable=True, next_step=_resume_command(self.directory))
        values, counts = steps.size_from_calculation(header, self.manifest["config"]["membrane"])
        if not counts["valid"]:
            notice = "Size calculation flagged by the website: " + (message or "valid=false")
            if notice not in self.record.setdefault("notices", []):
                self.record["notices"].append(notice)
        self._set(size_calculation=counts)
        return values

    def _evidence(self, stage, html, page_url=None):
        """Classify a page after ``stage`` was submitted.

        'done': the stage's files are listed and the next stage's form is offered
        (for the last stage: no further Membrane Builder form).
        'not_run': a ready page without the stage's files.
        'mismatch': the files are listed but the form is not the next stage's.
        'auto_submit': the page submits a form from its own script.
        'unknown': anything else (running, unparsed, stage without known files).
        """
        if steps.is_auto_submit(html):
            return "auto_submit"
        page = self._page(html, page_url)
        if stage not in steps.STAGE_FILES or page["job_id"] not in (None, str(self.manifest["source_job_id"])):
            return "unknown"
        last = steps.next_stage(stage) is None
        # The last page offers no next step, so the parser cannot call it ready.
        if page["state"] != "ready" and not (last and page["state"] == "unknown" and page["step_name"] == "input"):
            return "unknown"
        amber = self.manifest["config"].get("simulation", {}).get("force_field") == "amber"
        if not steps.stage_ran(page["artifacts"], self.manifest["source_job_id"], stage, amber=amber):
            return "not_run" if page["state"] == "ready" else "unknown"
        return "done" if steps.stage_of(_form(html)) == steps.next_stage(stage) else "mismatch"

    def _page(self, html, page_url=None):
        """Parsed page; known website notices are recorded instead of failing the run."""
        page, notices = steps.page_state(html, page_url)
        known = self.record.setdefault("notices", [])
        for notice in notices:
            if notice not in known:
                known.append(notice)
        return page

    def _complete(self, stage, page_path):
        if stage == "components":
            # The website's lipid penetration check, listed after the lipid build;
            # final validation reports it for review.
            self.record["penetration"] = steps.penetration_report(Path(page_path).read_text(encoding="utf-8"))
        self.record["completed"].append(stage)
        self._set(page=str(page_path), submitted=None)

    def _await(self, stage, *, wait, interval, deadline):
        """Poll the submitted step's recovery page until its files and the next form appear."""
        job = self.manifest["source_job_id"]
        step = steps.STAGE_STEP[stage]
        while True:
            response = self.web.request("GET", "", params=steps.recovery_params(job, step))
            busy = steps.is_limited(response.url) or steps.is_running(response.text)
            snapshot = self.root / f"poll-{stage}-{time.time_ns()}.html"
            atomic_write(snapshot, response.text)
            if not busy:
                page = self._page(response.text, response.url)
                if page["state"] == "auth_required":
                    self._report("membrane_auth_required", stage)
                    raise AuthError(key="build.session_expired", next_step=_resume_command(self.directory))
                if page["job_id"] not in (None, str(job)):
                    self._report("membrane_unrecognized", stage)
                    raise ToolError(key="build.preparation_wrong_job", next_step=shlex.join(["ls", "-l", str(snapshot)]))
                if page["state"] == "error":
                    self._report("membrane_failed", stage)
                    raise self._failure(snapshot, stage)
                evidence = self._evidence(stage, response.text, response.url)
                if evidence == "auto_submit":
                    self._report("membrane_unrecognized", stage)
                    raise snapshot_error(snapshot, "membrane.auto_submit")
                if evidence == "mismatch":
                    self._report("membrane_unrecognized", stage)
                    raise snapshot_error(snapshot, "membrane.next_form_unexpected")
                if evidence == "done":
                    self._complete(stage, snapshot)
                    return True
                if page["state"] == "ready":
                    if evidence == "not_run":
                        # The job is idle and its page lacks this stage's files:
                        # the POST was refused. Keep its intent as evidence; only
                        # an explicit resume may submit the step again.
                        response_path, intent = self._paths(stage)
                        stamp = time.time_ns()
                        for path in (response_path, intent):
                            if path.exists():
                                path.rename(path.with_name(f"{path.stem}.refused-{stamp}{path.suffix}"))
                        # Keep the page the step was submitted from: this
                        # recovery page already shows the following form.
                        self._set(submitted=None)
                        self._report("membrane_refused", stage)
                        raise ToolError(f"CHARMM-GUI did not run the {stage} step.", key="membrane.step_refused",
                                        params={"stage": stage}, category="remote_busy", retryable=True,
                                        next_step=_resume_command(self.directory))
                    self._report("membrane_unrecognized", stage)
                    raise snapshot_error(snapshot, "web.no_form")
            self._report("membrane_running", stage)
            if not wait:
                return False
            if time.monotonic() >= deadline:
                raise ToolError("Membrane Builder wait limit reached.", key="build.preparation_wait_limit",
                                category="wait_timeout", retryable=True, next_step=_resume_command(self.directory))
            time.sleep(min(interval, max(0, deadline - time.monotonic())))
