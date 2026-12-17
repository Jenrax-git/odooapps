import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Drop max_rate column removed in 19.0."""
    cr.execute("ALTER TABLE task_checklist DROP COLUMN IF EXISTS max_rate")
    _logger.info("task_check_list: dropped obsolete column max_rate")
