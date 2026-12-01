"""Import every model module here so Base.metadata (create_all, Alembic) sees all tables."""
from .core import AuditLog, OutboxEvent, User  # noqa: F401

# ---- app models below this line ----
from .knowledge import Article, ArticleFavorite, ArticleMember, ArticleVersion, StoredFile  # noqa: F401,E402
from .learning import (  # noqa: F401,E402
    Course, CourseSection, Enrollment, LearnerGroup, LearnerGroupMember, LearningNotice, LearningPath, Lesson, LessonProgress,
    PathAssignment, PathCourse, Submission,
)

# Registers the before_flush hook that gives new courses and contents their readable link name.
from ..services import slugs as _slugs  # noqa: F401,E402
