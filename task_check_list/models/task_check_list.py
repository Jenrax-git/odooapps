from odoo import api, fields, models


class TaskChecklist(models.Model):
    _name = "task.checklist"
    _description = "Checklist for Task"
    _order = "sequence, id"

    name = fields.Char(required=True)
    description = fields.Char()
    project_ids = fields.Many2many(
        "project.project",
        relation="task_checklist_project_rel",
        column1="checklist_id",
        column2="project_id",
        string="Projects",
        help="Leave empty for a global checklist (fallback for projects with no own checklists).",
    )
    sequence = fields.Integer(default=10)

    @staticmethod
    def _ids_from_m2m_commands(commands):
        ids = set()
        for cmd in (commands or []):
            if isinstance(cmd, (list, tuple)):
                if cmd[0] == 4:
                    ids.add(cmd[1])
                elif cmd[0] == 6:
                    ids.update(cmd[2] or [])
            elif isinstance(cmd, int):
                ids.add(cmd)
        return ids

    def _recompute_project_tasks_progress(self, project_ids):
        Task = self.env["project.task"]
        # available_checklist_ids only depends on the project of the task: its
        # cache does not notice a checklist added to or removed from a project
        Task.invalidate_model(["available_checklist_ids"])
        tasks = Task.search([("project_id", "in", list(project_ids))])
        if tasks:
            tasks._compute_checklist_progress()

    def unlink(self):
        project_ids = set(self.mapped("project_ids").ids)
        res = super().unlink()
        self._recompute_project_tasks_progress(project_ids)
        return res

    @api.model_create_multi
    def create(self, vals_list):
        gaining_first = {
            pid
            for v in vals_list
            for pid in self._ids_from_m2m_commands(v.get("project_ids"))
            if not self.search_count([("project_ids", "in", [pid])])
        }
        records = super().create(vals_list)
        if gaining_first:
            global_items = self.search([("project_ids", "=", False)])
            if global_items:
                tasks = self.env["project.task"].search(
                    [
                        ("project_id", "in", list(gaining_first)),
                        ("task_checklist", "in", global_items.ids),
                    ]
                )
                for task in tasks:
                    task.task_checklist -= global_items
        project_ids = {
            pid
            for v in vals_list
            for pid in self._ids_from_m2m_commands(v.get("project_ids"))
        }
        self._recompute_project_tasks_progress(project_ids)
        return records


class ProjectTask(models.Model):
    _inherit = "project.task"

    task_checklist = fields.Many2many(
        "task.checklist",
        string="Check List",
    )
    available_checklist_ids = fields.Many2many(
        "task.checklist",
        relation="project_task_available_checklist_rel",
        compute="_compute_available_checklist_ids",
    )
    checklist_progress = fields.Float(
        compute="_compute_checklist_progress",
        string="Progress",
        store=True,
    )

    @api.depends("project_id")
    def _compute_available_checklist_ids(self):
        all_cl = self.env["task.checklist"].search([])
        by_project = {}
        global_cl = self.env["task.checklist"]
        for cl in all_cl:
            if cl.project_ids:
                for proj in cl.project_ids:
                    by_project.setdefault(proj.id, self.env["task.checklist"])
                    by_project[proj.id] |= cl
            else:
                global_cl |= cl
        for task in self:
            pid = task.project_id.id
            task.available_checklist_ids = (
                by_project[pid] if pid in by_project else global_cl
            )

    @api.depends("task_checklist", "project_id")
    def _compute_checklist_progress(self):
        for task in self:
            total = len(task.available_checklist_ids)
            task.checklist_progress = (
                len(task.task_checklist) * 100.0 / total if total else 0.0
            )
