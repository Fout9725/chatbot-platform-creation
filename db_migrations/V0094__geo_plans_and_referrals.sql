-- GEO Factory: план-лимиты + реферальная система

-- 1. Добавляем поля счётчиков и подписки в geo_tenants
ALTER TABLE geo_tenants ADD COLUMN IF NOT EXISTS polls_this_month INT NOT NULL DEFAULT 0;
ALTER TABLE geo_tenants ADD COLUMN IF NOT EXISTS plan_expires_at TIMESTAMPTZ;
ALTER TABLE geo_tenants ADD COLUMN IF NOT EXISTS referral_code VARCHAR(32) UNIQUE;
ALTER TABLE geo_tenants ADD COLUMN IF NOT EXISTS referred_by UUID REFERENCES geo_tenants(id);

-- 2. Реферальная таблица
CREATE TABLE IF NOT EXISTS geo_referrals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    referrer_tenant_id UUID NOT NULL REFERENCES geo_tenants(id),
    referred_tenant_id UUID NOT NULL REFERENCES geo_tenants(id),
    referral_code VARCHAR(32) NOT NULL,
    level INT NOT NULL DEFAULT 1,
    commission_rate NUMERIC(5,2) NOT NULL DEFAULT 10.00,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    lifetime_earnings NUMERIC(12,2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(referred_tenant_id)
);
CREATE INDEX IF NOT EXISTS ix_geo_ref_referrer ON geo_referrals(referrer_tenant_id);
CREATE INDEX IF NOT EXISTS ix_geo_ref_code ON geo_referrals(referral_code);

-- 3. История выплат
CREATE TABLE IF NOT EXISTS geo_referral_payouts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    referrer_tenant_id UUID NOT NULL REFERENCES geo_tenants(id),
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    paid_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_geo_payout_referrer ON geo_referral_payouts(referrer_tenant_id);

-- 4. Комиссионные начисления
CREATE TABLE IF NOT EXISTS geo_referral_commissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    referral_id UUID NOT NULL REFERENCES geo_referrals(id),
    invoice_month DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    paid_amount NUMERIC(12,2) NOT NULL DEFAULT 0.00,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_geo_comm_referral ON geo_referral_commissions(referral_id);

-- 5. Функция генерации referral_code для новых тенантов
CREATE OR REPLACE FUNCTION geo_generate_referral_code()
RETURNS TRIGGER AS $$
BEGIN
    NEW.referral_code := upper(substr(md5(random()::text || NEW.id::text), 1, 8));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_geo_tenant_refcode ON geo_tenants;
CREATE TRIGGER trg_geo_tenant_refcode
    BEFORE INSERT ON geo_tenants
    FOR EACH ROW
    WHEN (NEW.referral_code IS NULL)
    EXECUTE FUNCTION geo_generate_referral_code();
