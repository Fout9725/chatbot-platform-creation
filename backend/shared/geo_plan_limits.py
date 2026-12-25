"""
GEO Factory: shared plan limits configuration.
All backend modules import this to enforce plan-based limits.
"""
import json

GEO_PLANS = {
    'trial': {
        'label': 'Free',
        'price_monthly': 0,
        'price_yearly': 0,
        'projects': 2,
        'queries_per_poll': 10,
        'polls_per_month': 5,
        'min_interval_hours': 168,
        'brands_per_project': 2,
        'regions': 1,
        'sources': 1,
        'history_days': 7,
        'team_members': 1,
        'allowed_models': ['openai/gpt-4o-mini'],
        'reports': True,
        'reports_per_month': 5,
        'api_access': False,
        'white_label': False,
        'support': 'Чат (бот+AI)',
        'referral_commission': 10.0,
        'referral_level': 1,
    },
    'basic': {
        'label': 'Basic',
        'price_monthly': 2990,
        'price_yearly': 29900,
        'projects': 5,
        'queries_per_poll': 30,
        'polls_per_month': 30,
        'min_interval_hours': 24,
        'brands_per_project': 5,
        'regions': 3,
        'sources': 2,
        'history_days': 30,
        'team_members': 3,
        'allowed_models': ['openai/gpt-4o-mini', 'yandexgpt/latest'],
        'reports': True,
        'reports_per_month': -1,
        'api_access': False,
        'white_label': False,
        'support': 'Чат (бот+AI)',
        'referral_commission': 10.0,
        'referral_level': 1,
    },
    'pro': {
        'label': 'Pro',
        'price_monthly': 9990,
        'price_yearly': 99900,
        'projects': 15,
        'queries_per_poll': 100,
        'polls_per_month': 120,
        'min_interval_hours': 6,
        'brands_per_project': 20,
        'regions': 10,
        'sources': 4,
        'history_days': 90,
        'team_members': -1,
        'allowed_models': None,
        'reports': True,
        'reports_per_month': -1,
        'api_access': True,
        'white_label': False,
        'support': 'Приоритет (живая)',
        'referral_commission': 20.0,
        'referral_level': 2,
        'referral_max_earnings': 100000,
    },
    'enterprise': {
        'label': 'Enterprise',
        'price_monthly': 29990,
        'price_yearly': 299900,
        'projects': -1,
        'queries_per_poll': 300,
        'polls_per_month': -1,
        'min_interval_hours': 1,
        'brands_per_project': -1,
        'regions': -1,
        'sources': -1,
        'history_days': -1,
        'team_members': -1,
        'allowed_models': None,
        'reports': True,
        'reports_per_month': -1,
        'api_access': True,
        'white_label': True,
        'support': 'Персональный менеджер + SLA',
        'referral_commission': 30.0,
        'referral_level': 3,
        'referral_max_earnings': -1,
    },
}

REFERRAL_LEVELS = {
    1: {'commission': 10.0, 'min_referrals': 0, 'label': 'Приведи друга'},
    2: {'commission': 20.0, 'min_referrals': 5, 'label': 'Партнёр'},
    3: {'commission': 30.0, 'min_referrals': 10, 'label': 'Агентство'},
    4: {'commission': 40.0, 'min_referrals': 20, 'label': 'Интегратор'},
}

COMMISSION_OVERRIDES = {
    'partner': {'commission': 20.0, 'referral_level': 2, 'referral_max_earnings': 100000},
}


def get_plan(plan_id: str) -> dict:
    return GEO_PLANS.get(plan_id, GEO_PLANS['trial'])


def get_referral_level(active_referrals: int) -> int:
    for level_id, cfg in sorted(REFERRAL_LEVELS.items(), reverse=True):
        if active_referrals >= cfg['min_referrals']:
            return level_id
    return 1


def get_effective_commission(plan_id: str, active_referrals: int) -> float:
    override = COMMISSION_OVERRIDES.get(plan_id)
    if override:
        return override['commission']
    level = get_referral_level(active_referrals)
    return REFERRAL_LEVELS[level]['commission']


def check_plan_limit(tenant_plan: str, limit_name: str, current_value: int) -> tuple[bool, int]:
    if limit_name == 'polls_this_month':
        limit = GEO_PLANS.get(tenant_plan, GEO_PLANS['trial']).get('polls_per_month', 0)
        if limit == -1:
            return True, 0
        return current_value < limit, limit - current_value
    plan = get_plan(tenant_plan)
    limit = plan.get(limit_name, 0)
    if limit == -1:
        return True, 0
    if current_value >= limit:
        return False, limit - current_value
    return True, limit - current_value


def get_plan_badge_style(plan_id: str) -> str:
    styles = {
        'trial': 'bg-yellow-500/20 text-yellow-200',
        'basic': 'bg-blue-500/20 text-blue-200',
        'pro': 'bg-purple-500/20 text-purple-200',
        'enterprise': 'bg-green-500/20 text-green-200',
    }
    return styles.get(plan_id, 'bg-gray-500/20 text-gray-200')
