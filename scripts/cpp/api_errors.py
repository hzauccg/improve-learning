"""Stop offline production on exhausted credits instead of retrying every section."""
class CreditBalanceError(RuntimeError):
    pass


def check_credit(error):
    if not isinstance(error,dict):return
    if error.get('code') in ('credit_balance_exhausted','insufficient_quota'):
        raise CreditBalanceError('OpenAI API credits exhausted; replenish credits, then resume cached work.')
