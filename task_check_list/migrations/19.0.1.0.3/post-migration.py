import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Populate task_checklist_project_rel from the old project_id column."""
    cr.execute(
        """
        INSERT INTO task_checklist_project_rel (checklist_id, project_id)
        SELECT id, project_id
        FROM task_checklist
        WHERE project_id IS NOT NULL
        ON CONFLICT DO NOTHING
        """
    )
    _logger.info(
        "task_check_list migration: populated project M2M from project_id column (%d rows)",
        cr.rowcount,
    )
