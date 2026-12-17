from collections.abc import Iterator
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.llm.provider import LLMProvider
from app.services.analysis_service import AnalysisService
from app.services.demo_service import DemoService
from app.services.draft_service import DraftService
from app.services.portfolio_service import PortfolioService
from app.services.process_service import ProcessService
from app.services.template_service import TemplateService
from app.services.usage_service import UsageService


def get_session(request: Request) -> Iterator[Session]:
    session: Session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_provider(request: Request) -> LLMProvider:
    provider: LLMProvider = request.app.state.llm_provider
    return provider


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SessionDep = Annotated[Session, Depends(get_session)]
ProviderDep = Annotated[LLMProvider, Depends(get_provider)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]

VISITOR_COOKIE = "apd_visitor"
VISITOR_COOKIE_MAX_AGE = 7 * 24 * 60 * 60


def get_visitor_id(request: Request, response: Response, settings: SettingsDep) -> UUID | None:
    """The anonymous browser behind a request on the public demo (ADR 0019, RS-110).

    Reads the `apd_visitor` cookie, or issues a new random id when it is missing or invalid.
    The id scopes the process lists only and grants nothing. Outside the public demo there is
    no visitor: no cookie is set and the lists hold every process.
    """
    if not settings.public_demo:
        return None
    try:
        return UUID(request.cookies.get(VISITOR_COOKIE, ""))
    except ValueError:
        visitor_id = uuid4()
    response.set_cookie(
        VISITOR_COOKIE,
        str(visitor_id),
        max_age=VISITOR_COOKIE_MAX_AGE,
        path="/api",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return visitor_id


VisitorDep = Annotated[UUID | None, Depends(get_visitor_id)]


def get_process_service(session: SessionDep) -> ProcessService:
    return ProcessService(session)


def get_analysis_service(
    session: SessionDep, provider: ProviderDep, settings: SettingsDep
) -> AnalysisService:
    return AnalysisService(session, provider, llm_daily_limit=settings.llm_daily_limit)


ProcessServiceDep = Annotated[ProcessService, Depends(get_process_service)]
AnalysisServiceDep = Annotated[AnalysisService, Depends(get_analysis_service)]


def get_demo_service(processes: ProcessServiceDep, analyses: AnalysisServiceDep) -> DemoService:
    return DemoService(processes, analyses)


DemoServiceDep = Annotated[DemoService, Depends(get_demo_service)]


def get_template_service() -> TemplateService:
    return TemplateService()


TemplateServiceDep = Annotated[TemplateService, Depends(get_template_service)]


def get_usage_service(session: SessionDep) -> UsageService:
    return UsageService(session)


UsageServiceDep = Annotated[UsageService, Depends(get_usage_service)]


def get_portfolio_service(session: SessionDep) -> PortfolioService:
    return PortfolioService(session)


PortfolioServiceDep = Annotated[PortfolioService, Depends(get_portfolio_service)]


def require_process_drafts(settings: SettingsDep) -> None:
    """AI drafts answer 404 until the deployment turns them on (RS-98, ADR 0017).

    A dependency runs before the body is validated, so an invalid body gets 404 too.
    """
    if not settings.process_drafts_enabled:
        raise NotFoundError("AI drafts are not enabled on this deployment")


def get_draft_service(provider: ProviderDep) -> DraftService:
    return DraftService(provider)


DraftServiceDep = Annotated[DraftService, Depends(get_draft_service)]
