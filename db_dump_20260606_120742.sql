--
-- PostgreSQL database dump
--

-- Dumped from database version 16.4
-- Dumped by pg_dump version 16.4

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_sessions (
    id integer NOT NULL,
    token character varying(255) NOT NULL,
    expires_at timestamp without time zone NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: admin_sessions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.admin_sessions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: admin_sessions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.admin_sessions_id_seq OWNED BY public.admin_sessions.id;


--
-- Name: bot_analytics; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_analytics (
    id integer NOT NULL,
    bot_id integer,
    date date NOT NULL,
    messages_count integer DEFAULT 0,
    unique_users_count integer DEFAULT 0
);


--
-- Name: bot_analytics_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_analytics_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_analytics_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_analytics_id_seq OWNED BY public.bot_analytics.id;


--
-- Name: bot_builder_history; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_builder_history (
    id integer NOT NULL,
    user_id character varying(255) NOT NULL,
    mode character varying(50) NOT NULL,
    user_prompt text NOT NULL,
    bot_config jsonb NOT NULL,
    conversation_history jsonb DEFAULT '[]'::jsonb,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT bot_builder_history_mode_check CHECK (((mode)::text = ANY ((ARRAY['visual'::character varying, 'professional'::character varying])::text[])))
);


--
-- Name: TABLE bot_builder_history; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.bot_builder_history IS 'История создания ботов через ИИ-агента';


--
-- Name: COLUMN bot_builder_history.user_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.bot_builder_history.user_id IS 'ID пользователя из AuthContext';


--
-- Name: COLUMN bot_builder_history.mode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.bot_builder_history.mode IS 'Режим конструктора: visual или professional';


--
-- Name: COLUMN bot_builder_history.user_prompt; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.bot_builder_history.user_prompt IS 'Текстовый запрос пользователя';


--
-- Name: COLUMN bot_builder_history.bot_config; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.bot_builder_history.bot_config IS 'JSON конфигурация сгенерированного бота';


--
-- Name: COLUMN bot_builder_history.conversation_history; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.bot_builder_history.conversation_history IS 'История диалога с ИИ-агентом';


--
-- Name: bot_builder_history_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_builder_history_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_builder_history_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_builder_history_id_seq OWNED BY public.bot_builder_history.id;


--
-- Name: bot_feedback; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_feedback (
    id integer NOT NULL,
    bot_id integer,
    message_id integer,
    user_id bigint NOT NULL,
    feedback_type character varying(20) NOT NULL,
    comment text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: bot_feedback_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_feedback_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_feedback_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_feedback_id_seq OWNED BY public.bot_feedback.id;


--
-- Name: bot_groups; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_groups (
    id integer NOT NULL,
    user_id bigint NOT NULL,
    chat_id bigint NOT NULL,
    chat_title text NOT NULL,
    chat_type character varying(50) NOT NULL,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


--
-- Name: bot_groups_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_groups_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_groups_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_groups_id_seq OWNED BY public.bot_groups.id;


--
-- Name: bot_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_messages (
    id integer NOT NULL,
    bot_id integer,
    user_id character varying(100),
    message_text text,
    direction character varying(10),
    platform character varying(50),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT bot_messages_direction_check CHECK (((direction)::text = ANY ((ARRAY['in'::character varying, 'out'::character varying])::text[])))
);


--
-- Name: bot_messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_messages_id_seq OWNED BY public.bot_messages.id;


--
-- Name: bot_stats; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_stats (
    id integer NOT NULL,
    bot_id integer,
    date date DEFAULT CURRENT_DATE,
    total_users integer DEFAULT 0,
    total_messages integer DEFAULT 0,
    active_users integer DEFAULT 0
);


--
-- Name: bot_stats_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_stats_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_stats_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_stats_id_seq OWNED BY public.bot_stats.id;


--
-- Name: bot_training_data; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bot_training_data (
    id integer NOT NULL,
    bot_id integer,
    question text NOT NULL,
    answer text NOT NULL,
    category character varying(100),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: bot_training_data_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bot_training_data_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bot_training_data_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bot_training_data_id_seq OWNED BY public.bot_training_data.id;


--
-- Name: bots; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bots (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    bot_type character varying(50) NOT NULL,
    platform character varying(50) NOT NULL,
    description text,
    telegram_token character varying(255),
    telegram_username character varying(255),
    webhook_url character varying(500),
    status character varying(20) DEFAULT 'draft'::character varying,
    scenarios jsonb,
    settings jsonb,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: bots_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bots_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bots_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bots_id_seq OWNED BY public.bots.id;


--
-- Name: crm_integrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.crm_integrations (
    id integer NOT NULL,
    bot_id integer,
    crm_type character varying(50) NOT NULL,
    api_key text,
    webhook_url text,
    settings jsonb,
    is_active boolean DEFAULT true,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: crm_integrations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.crm_integrations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: crm_integrations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.crm_integrations_id_seq OWNED BY public.crm_integrations.id;


--
-- Name: document_queue; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_queue (
    id integer NOT NULL,
    bot_id integer,
    user_id bigint,
    file_url text NOT NULL,
    file_type character varying(50) NOT NULL,
    processing_status character varying(20) DEFAULT 'pending'::character varying,
    extracted_text text,
    metadata jsonb,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    processed_at timestamp without time zone
);


--
-- Name: document_queue_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_queue_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_queue_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_queue_id_seq OWNED BY public.document_queue.id;


--
-- Name: expert_answers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.expert_answers (
    id integer NOT NULL,
    telegram_id text NOT NULL,
    question_number integer NOT NULL,
    question_text text NOT NULL,
    answer text NOT NULL,
    created_at timestamp without time zone DEFAULT now()
);


--
-- Name: expert_answers_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.expert_answers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: expert_answers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.expert_answers_id_seq OWNED BY public.expert_answers.id;


--
-- Name: expert_processed_updates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.expert_processed_updates (
    update_id bigint NOT NULL,
    created_at timestamp without time zone DEFAULT now()
);


--
-- Name: expert_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.expert_users (
    id integer NOT NULL,
    telegram_id text NOT NULL,
    username text,
    first_name text,
    payment_status text DEFAULT 'unpaid'::text,
    status text DEFAULT 'new'::text,
    question_step integer DEFAULT 0,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    CONSTRAINT expert_users_payment_status_check CHECK ((payment_status = ANY (ARRAY['unpaid'::text, 'pay'::text, 'paid'::text]))),
    CONSTRAINT expert_users_status_check CHECK ((status = ANY (ARRAY['new'::text, 'completed'::text, 'finished'::text, 'generating'::text])))
);


--
-- Name: expert_users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.expert_users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: expert_users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.expert_users_id_seq OWNED BY public.expert_users.id;


--
-- Name: geo_brands; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_brands (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    name character varying(255) NOT NULL,
    aliases text[] DEFAULT '{}'::text[] NOT NULL,
    is_own boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    project_id uuid
);


--
-- Name: geo_content_drafts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_content_drafts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    query_id uuid NOT NULL,
    title character varying(512) NOT NULL,
    body_md text NOT NULL,
    language character varying(8) DEFAULT 'ru'::character varying NOT NULL,
    factoid_score real DEFAULT 0.0 NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    status character varying(32) DEFAULT 'draft'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_cron_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_cron_runs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    kind text NOT NULL,
    tenants_processed integer DEFAULT 0 NOT NULL,
    queries_polled integer DEFAULT 0 NOT NULL,
    responses_collected integer DEFAULT 0 NOT NULL,
    mentions_found integer DEFAULT 0 NOT NULL,
    pubs_checked integer DEFAULT 0 NOT NULL,
    errors integer DEFAULT 0 NOT NULL,
    duration_ms integer DEFAULT 0 NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone
);


--
-- Name: geo_drafts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_drafts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    query_id uuid,
    title text NOT NULL,
    content_md text DEFAULT ''::text NOT NULL,
    target_keywords text[] DEFAULT ARRAY[]::text[],
    status text DEFAULT 'draft'::text NOT NULL,
    model text,
    word_count integer DEFAULT 0,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    published_url text,
    published_at timestamp with time zone,
    project_id uuid
);


--
-- Name: geo_llm_responses; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_llm_responses (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    query_id uuid NOT NULL,
    provider character varying(50) NOT NULL,
    model character varying(100) NOT NULL,
    raw_text text NOT NULL,
    citations jsonb DEFAULT '[]'::jsonb NOT NULL,
    meta jsonb DEFAULT '{}'::jsonb NOT NULL,
    polled_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_mentions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_mentions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    response_id uuid NOT NULL,
    brand_id uuid NOT NULL,
    sentiment character varying(16) DEFAULT 'neutral'::character varying NOT NULL,
    sentiment_score real DEFAULT 0.0 NOT NULL,
    "position" integer DEFAULT 0 NOT NULL,
    snippet character varying(1024) DEFAULT ''::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_projects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_projects (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_default boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_publication_checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_publication_checks (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    publication_id uuid NOT NULL,
    provider text NOT NULL,
    found boolean DEFAULT false NOT NULL,
    snippet text,
    raw_response text,
    checked_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_publication_checks_v2; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_publication_checks_v2 (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    publication_id uuid NOT NULL,
    provider text NOT NULL,
    found boolean DEFAULT false NOT NULL,
    snippet text,
    raw_response text,
    checked_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: geo_publications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_publications (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    draft_id uuid NOT NULL,
    platform character varying(32) DEFAULT 'unknown'::character varying NOT NULL,
    external_url character varying(1024),
    status character varying(32) DEFAULT 'live'::character varying NOT NULL,
    published_at timestamp with time zone,
    error character varying(1024),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    title text,
    url text,
    query_id uuid,
    notes text,
    last_check_at timestamp with time zone,
    last_check_found boolean
);


--
-- Name: geo_publications_v2; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_publications_v2 (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    draft_id uuid,
    query_id uuid,
    title text NOT NULL,
    url text NOT NULL,
    platform text,
    status text DEFAULT 'live'::text NOT NULL,
    notes text,
    published_at timestamp with time zone,
    last_check_at timestamp with time zone,
    last_check_found boolean,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    extra_urls jsonb DEFAULT '[]'::jsonb NOT NULL,
    project_id uuid
);


--
-- Name: geo_schedule_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_schedule_runs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid,
    kind text NOT NULL,
    status text DEFAULT 'ok'::text NOT NULL,
    polled integer DEFAULT 0,
    responses integer DEFAULT 0,
    mentions integer DEFAULT 0,
    checked integer DEFAULT 0,
    found integer DEFAULT 0,
    error text,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone
);


--
-- Name: geo_tenants; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_tenants (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(255) NOT NULL,
    plan character varying(50) DEFAULT 'trial'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    poll_enabled boolean DEFAULT true NOT NULL,
    poll_interval_hours integer DEFAULT 24 NOT NULL,
    pub_check_enabled boolean DEFAULT true NOT NULL,
    pub_check_interval_hours integer DEFAULT 48 NOT NULL,
    last_auto_poll_at timestamp with time zone,
    last_auto_pub_check_at timestamp with time zone
);


--
-- Name: geo_tracked_queries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_tracked_queries (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    text text NOT NULL,
    language character varying(8) DEFAULT 'ru'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    category character varying(32) DEFAULT NULL::character varying,
    intent character varying(32) DEFAULT NULL::character varying,
    notes text,
    source character varying(32) DEFAULT 'manual'::character varying,
    project_id uuid
);


--
-- Name: geo_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.geo_users (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    email character varying(255) NOT NULL,
    hashed_password character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    is_owner boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: knowledge_updates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.knowledge_updates (
    id integer NOT NULL,
    bot_id integer,
    update_type character varying(50) NOT NULL,
    source character varying(100),
    entries_added integer DEFAULT 0,
    entries_updated integer DEFAULT 0,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: knowledge_updates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.knowledge_updates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: knowledge_updates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.knowledge_updates_id_seq OWNED BY public.knowledge_updates.id;


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    id integer NOT NULL,
    bot_id integer,
    user_id bigint NOT NULL,
    username character varying(255),
    message_text text NOT NULL,
    response_text text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.messages_id_seq OWNED BY public.messages.id;


--
-- Name: neurophoto_generations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.neurophoto_generations (
    id integer NOT NULL,
    telegram_id bigint NOT NULL,
    prompt text NOT NULL,
    model character varying(50) NOT NULL,
    effect character varying(50),
    image_url text,
    is_paid boolean DEFAULT false,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: neurophoto_generations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.neurophoto_generations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: neurophoto_generations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.neurophoto_generations_id_seq OWNED BY public.neurophoto_generations.id;


--
-- Name: neurophoto_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.neurophoto_users (
    telegram_id bigint NOT NULL,
    username character varying(255),
    first_name character varying(255) NOT NULL,
    free_generations integer DEFAULT 3,
    paid_generations integer DEFAULT 0,
    total_used integer DEFAULT 0,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    last_generation_at timestamp without time zone,
    preferred_model character varying(100) DEFAULT 'gemini-2.5-flash-image'::character varying,
    last_prompt text
);


--
-- Name: order_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.order_items (
    id integer NOT NULL,
    order_id integer,
    product_id character varying(100),
    product_name character varying(255) NOT NULL,
    product_price numeric(10,2) NOT NULL,
    quantity integer DEFAULT 1,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: order_items_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.order_items_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: order_items_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.order_items_id_seq OWNED BY public.order_items.id;


--
-- Name: orders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.orders (
    id integer NOT NULL,
    order_number character varying(50) NOT NULL,
    user_name character varying(255) NOT NULL,
    user_email character varying(255) NOT NULL,
    user_phone character varying(50),
    amount numeric(10,2) NOT NULL,
    robokassa_inv_id integer,
    status character varying(20) DEFAULT 'pending'::character varying,
    payment_url text,
    delivery_address text,
    order_comment text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    paid_at timestamp without time zone
);


--
-- Name: orders_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.orders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: orders_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.orders_id_seq OWNED BY public.orders.id;


--
-- Name: platform_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_users (
    id integer NOT NULL,
    email character varying(255) NOT NULL,
    username character varying(100),
    password_hash character varying(255) NOT NULL,
    full_name character varying(255),
    phone character varying(50),
    avatar_url text,
    email_verified boolean DEFAULT false,
    is_active boolean DEFAULT true,
    role character varying(50) DEFAULT 'user'::character varying,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    last_login_at timestamp without time zone,
    metadata jsonb DEFAULT '{}'::jsonb,
    plan_type character varying(50) DEFAULT 'free'::character varying
);


--
-- Name: platform_users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_users_id_seq OWNED BY public.platform_users.id;


--
-- Name: poll_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.poll_templates (
    id integer NOT NULL,
    user_id bigint NOT NULL,
    template_name character varying(255) NOT NULL,
    chat_id bigint NOT NULL,
    poll_question text NOT NULL,
    poll_options text[] NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: poll_templates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.poll_templates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: poll_templates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.poll_templates_id_seq OWNED BY public.poll_templates.id;


--
-- Name: procurement_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.procurement_logs (
    id integer NOT NULL,
    tender_id integer NOT NULL,
    action character varying(100) NOT NULL,
    details text,
    ai_reasoning text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: procurement_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.procurement_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: procurement_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.procurement_logs_id_seq OWNED BY public.procurement_logs.id;


--
-- Name: procurement_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.procurement_messages (
    id integer NOT NULL,
    tender_id integer NOT NULL,
    supplier_id integer,
    direction character varying(10) NOT NULL,
    message_type character varying(50) DEFAULT 'rfq'::character varying,
    subject character varying(500),
    body text NOT NULL,
    sent_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    is_auto_reply boolean DEFAULT false
);


--
-- Name: procurement_messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.procurement_messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: procurement_messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.procurement_messages_id_seq OWNED BY public.procurement_messages.id;


--
-- Name: procurement_proposals; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.procurement_proposals (
    id integer NOT NULL,
    tender_id integer NOT NULL,
    supplier_id integer NOT NULL,
    price_per_unit numeric(12,2),
    total_price numeric(12,2),
    delivery_days integer,
    payment_terms text,
    additional_info text,
    raw_response text,
    ai_score numeric(5,2),
    rank integer,
    parsed_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    price numeric(12,2),
    currency character varying(10) DEFAULT 'RUB'::character varying,
    warranty_months integer,
    proposal_text text,
    score numeric(5,2),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: procurement_proposals_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.procurement_proposals_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: procurement_proposals_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.procurement_proposals_id_seq OWNED BY public.procurement_proposals.id;


--
-- Name: procurement_suppliers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.procurement_suppliers (
    id integer NOT NULL,
    tender_id integer NOT NULL,
    company_name character varying(500) NOT NULL,
    email character varying(500),
    website character varying(1000),
    contact_person character varying(300),
    source character varying(100) DEFAULT 'search'::character varying,
    status character varying(30) DEFAULT 'found'::character varying,
    found_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: procurement_suppliers_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.procurement_suppliers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: procurement_suppliers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.procurement_suppliers_id_seq OWNED BY public.procurement_suppliers.id;


--
-- Name: procurement_tenders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.procurement_tenders (
    id integer NOT NULL,
    owner_id character varying(100) NOT NULL,
    title character varying(500) NOT NULL,
    description text NOT NULL,
    specifications text,
    criteria text,
    budget_max numeric(12,2),
    min_suppliers integer DEFAULT 5,
    response_deadline_days integer DEFAULT 3,
    status character varying(30) DEFAULT 'draft'::character varying,
    winner_supplier_id integer,
    ai_report text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    response_deadline timestamp without time zone,
    CONSTRAINT procurement_tenders_status_check CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'searching'::character varying, 'collecting'::character varying, 'analyzing'::character varying, 'awaiting_decision'::character varying, 'approved'::character varying, 'rejected'::character varying, 'cancelled'::character varying])::text[])))
);


--
-- Name: procurement_tenders_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.procurement_tenders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: procurement_tenders_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.procurement_tenders_id_seq OWNED BY public.procurement_tenders.id;


--
-- Name: qualifier_answers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.qualifier_answers (
    id integer NOT NULL,
    user_id bigint NOT NULL,
    niche text,
    pain text,
    automation_level text,
    sales_channel text,
    completed_at timestamp without time zone,
    created_at timestamp without time zone DEFAULT now()
);


--
-- Name: qualifier_answers_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.qualifier_answers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: qualifier_answers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.qualifier_answers_id_seq OWNED BY public.qualifier_answers.id;


--
-- Name: qualifier_leads; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.qualifier_leads (
    id integer NOT NULL,
    user_id bigint NOT NULL,
    contact_name text,
    contact_phone text,
    contact_telegram text,
    preferred_format text,
    preferred_time text,
    status text DEFAULT 'new'::text,
    created_at timestamp without time zone DEFAULT now()
);


--
-- Name: qualifier_leads_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.qualifier_leads_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: qualifier_leads_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.qualifier_leads_id_seq OWNED BY public.qualifier_leads.id;


--
-- Name: qualifier_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.qualifier_users (
    id integer NOT NULL,
    user_id bigint NOT NULL,
    username text,
    first_name text,
    created_at timestamp without time zone DEFAULT now(),
    utm_source text,
    current_state text DEFAULT 'start'::text,
    last_active_at timestamp without time zone DEFAULT now()
);


--
-- Name: qualifier_users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.qualifier_users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: qualifier_users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.qualifier_users_id_seq OWNED BY public.qualifier_users.id;


--
-- Name: scheduled_polls; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.scheduled_polls (
    id integer NOT NULL,
    template_id integer,
    user_id bigint NOT NULL,
    chat_id bigint NOT NULL,
    poll_question text NOT NULL,
    poll_options text[] NOT NULL,
    scheduled_time timestamp without time zone NOT NULL,
    status character varying(50) DEFAULT 'pending'::character varying,
    sent_at timestamp without time zone,
    error_message text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: scheduled_polls_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.scheduled_polls_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: scheduled_polls_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.scheduled_polls_id_seq OWNED BY public.scheduled_polls.id;


--
-- Name: schema_migrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_migrations (
    version character varying(50) NOT NULL,
    applied_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: user_states; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_states (
    user_id bigint NOT NULL,
    state character varying(100) DEFAULT 'idle'::character varying,
    state_data text,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: admin_sessions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_sessions ALTER COLUMN id SET DEFAULT nextval('public.admin_sessions_id_seq'::regclass);


--
-- Name: bot_analytics id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_analytics ALTER COLUMN id SET DEFAULT nextval('public.bot_analytics_id_seq'::regclass);


--
-- Name: bot_builder_history id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_builder_history ALTER COLUMN id SET DEFAULT nextval('public.bot_builder_history_id_seq'::regclass);


--
-- Name: bot_feedback id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_feedback ALTER COLUMN id SET DEFAULT nextval('public.bot_feedback_id_seq'::regclass);


--
-- Name: bot_groups id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_groups ALTER COLUMN id SET DEFAULT nextval('public.bot_groups_id_seq'::regclass);


--
-- Name: bot_messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_messages ALTER COLUMN id SET DEFAULT nextval('public.bot_messages_id_seq'::regclass);


--
-- Name: bot_stats id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_stats ALTER COLUMN id SET DEFAULT nextval('public.bot_stats_id_seq'::regclass);


--
-- Name: bot_training_data id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_training_data ALTER COLUMN id SET DEFAULT nextval('public.bot_training_data_id_seq'::regclass);


--
-- Name: bots id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bots ALTER COLUMN id SET DEFAULT nextval('public.bots_id_seq'::regclass);


--
-- Name: crm_integrations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crm_integrations ALTER COLUMN id SET DEFAULT nextval('public.crm_integrations_id_seq'::regclass);


--
-- Name: document_queue id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_queue ALTER COLUMN id SET DEFAULT nextval('public.document_queue_id_seq'::regclass);


--
-- Name: expert_answers id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_answers ALTER COLUMN id SET DEFAULT nextval('public.expert_answers_id_seq'::regclass);


--
-- Name: expert_users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_users ALTER COLUMN id SET DEFAULT nextval('public.expert_users_id_seq'::regclass);


--
-- Name: knowledge_updates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_updates ALTER COLUMN id SET DEFAULT nextval('public.knowledge_updates_id_seq'::regclass);


--
-- Name: messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages ALTER COLUMN id SET DEFAULT nextval('public.messages_id_seq'::regclass);


--
-- Name: neurophoto_generations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.neurophoto_generations ALTER COLUMN id SET DEFAULT nextval('public.neurophoto_generations_id_seq'::regclass);


--
-- Name: order_items id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items ALTER COLUMN id SET DEFAULT nextval('public.order_items_id_seq'::regclass);


--
-- Name: orders id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders ALTER COLUMN id SET DEFAULT nextval('public.orders_id_seq'::regclass);


--
-- Name: platform_users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users ALTER COLUMN id SET DEFAULT nextval('public.platform_users_id_seq'::regclass);


--
-- Name: poll_templates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.poll_templates ALTER COLUMN id SET DEFAULT nextval('public.poll_templates_id_seq'::regclass);


--
-- Name: procurement_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_logs ALTER COLUMN id SET DEFAULT nextval('public.procurement_logs_id_seq'::regclass);


--
-- Name: procurement_messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_messages ALTER COLUMN id SET DEFAULT nextval('public.procurement_messages_id_seq'::regclass);


--
-- Name: procurement_proposals id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_proposals ALTER COLUMN id SET DEFAULT nextval('public.procurement_proposals_id_seq'::regclass);


--
-- Name: procurement_suppliers id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_suppliers ALTER COLUMN id SET DEFAULT nextval('public.procurement_suppliers_id_seq'::regclass);


--
-- Name: procurement_tenders id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_tenders ALTER COLUMN id SET DEFAULT nextval('public.procurement_tenders_id_seq'::regclass);


--
-- Name: qualifier_answers id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_answers ALTER COLUMN id SET DEFAULT nextval('public.qualifier_answers_id_seq'::regclass);


--
-- Name: qualifier_leads id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_leads ALTER COLUMN id SET DEFAULT nextval('public.qualifier_leads_id_seq'::regclass);


--
-- Name: qualifier_users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_users ALTER COLUMN id SET DEFAULT nextval('public.qualifier_users_id_seq'::regclass);


--
-- Name: scheduled_polls id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scheduled_polls ALTER COLUMN id SET DEFAULT nextval('public.scheduled_polls_id_seq'::regclass);


--
-- Data for Name: admin_sessions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.admin_sessions (id, token, expires_at, created_at) FROM stdin;
1	CbhQ5uOGOyeDZXdEJJd_kPh3QaRkIxhj-D8JL3eHuVJK4AU4Hw2Jsm3I_c5qzNgk	2026-05-31 13:28:33.635813	2026-05-30 13:28:33.635813
2	hqqnj7sFM-halbmdmof1dk_Fhe-2QvRCBcyA3NJiEqbM-aDnAc2FQYNeFkAaggsv	2026-05-31 13:28:43.621623	2026-05-30 13:28:43.621623
\.


--
-- Data for Name: bot_analytics; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_analytics (id, bot_id, date, messages_count, unique_users_count) FROM stdin;
\.


--
-- Data for Name: bot_builder_history; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_builder_history (id, user_id, mode, user_prompt, bot_config, conversation_history, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: bot_feedback; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_feedback (id, bot_id, message_id, user_id, feedback_type, comment, created_at) FROM stdin;
\.


--
-- Data for Name: bot_groups; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_groups (id, user_id, chat_id, chat_title, chat_type, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: bot_messages; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_messages (id, bot_id, user_id, message_text, direction, platform, created_at) FROM stdin;
\.


--
-- Data for Name: bot_stats; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_stats (id, bot_id, date, total_users, total_messages, active_users) FROM stdin;
\.


--
-- Data for Name: bot_training_data; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bot_training_data (id, bot_id, question, answer, category, created_at, updated_at) FROM stdin;
1	\N	привет	Здравствуйте! Чем могу помочь?	greeting	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
2	\N	здравствуйте	Привет! Рад вас видеть!	greeting	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
3	\N	добрый день	Добрый день! Как дела?	greeting	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
4	\N	как дела	Отлично, спасибо! А у вас?	greeting	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
5	\N	спасибо	Всегда пожалуйста!	gratitude	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
6	\N	благодарю	Рад помочь!	gratitude	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
7	\N	помощь	Конечно помогу! Опишите вашу задачу подробнее.	help	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
8	\N	что ты умеешь	Я могу отвечать на вопросы, помогать с информацией и обучаться на ваших примерах!	help	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
9	\N	пока	До свидания! Обращайтесь ещё!	goodbye	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
10	\N	до свидания	Пока! Хорошего дня!	goodbye	2026-05-30 12:11:30.456772	2026-05-30 12:11:30.456772
\.


--
-- Data for Name: bots; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.bots (id, name, bot_type, platform, description, telegram_token, telegram_username, webhook_url, status, scenarios, settings, created_at, updated_at) FROM stdin;
1	Помощник продаж	ai-agent	telegram	ИИ-агент для автоматизации продаж в Instagram и WhatsApp	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	active	[{"text": "Здравствуйте! Я помогу вам с выбором товара.", "type": "greeting"}, {"type": "questions", "questions": ["Какой бюджет?", "Какие характеристики важны?"]}]	{"auto_reply": true, "work_hours": "24/7"}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
2	Клиентская поддержка	chatbot	telegram	Бот для обработки обращений клиентов в Telegram	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	active	[{"text": "Здравствуйте! Опишите вашу проблему, и я помогу.", "type": "greeting"}, {"type": "faq", "items": [{"a": "Выберите товар и нажмите Купить", "q": "Как оформить заказ?"}]}]	{"auto_reply": true, "escalate_to_human": true}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
3	HR-ассистент	ai-employee	telegram	ИИ-сотрудник для подбора персонала и онбординга	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	active	[{"text": "Привет! Я HR-бот. Помогу с вопросами о вакансиях.", "type": "greeting"}, {"type": "collect_resume", "fields": ["ФИО", "Опыт", "Email"]}]	{"auto_reply": true, "save_applications": true}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
4	Контент-менеджер	ai-agent	telegram	Автоматизация публикаций в социальных сетях	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	draft	[{"text": "Я помогу запланировать публикации.", "type": "greeting"}, {"type": "schedule", "platforms": ["Instagram", "VK", "Facebook"]}]	{"auto_reply": true, "content_generation": true}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
5	Бухгалтер-помощник	ai-employee	telegram	ИИ для автоматизации финансового учета	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	draft	[{"text": "Здравствуйте! Загрузите чек или опишите расход.", "type": "greeting"}, {"type": "expense_tracking", "categories": ["Офис", "Транспорт", "Еда"]}]	{"auto_reply": true, "categorize_expenses": true}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
6	Помощник записи	chatbot	telegram	Бот для записи клиентов в салоны красоты и клиники	8059737467:AAEywpOOuZBvzCu35gSqZetsxgZzwULHCjc	helplide_bot	\N	active	[{"text": "Добро пожаловать! Выберите услугу и время записи.", "type": "greeting"}, {"type": "booking", "services": ["Стрижка", "Маникюр", "Массаж"]}]	{"auto_reply": true, "send_reminders": true}	2026-05-30 12:11:30.096778	2026-05-30 12:11:30.096778
\.


--
-- Data for Name: crm_integrations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.crm_integrations (id, bot_id, crm_type, api_key, webhook_url, settings, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: document_queue; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.document_queue (id, bot_id, user_id, file_url, file_type, processing_status, extracted_text, metadata, created_at, processed_at) FROM stdin;
\.


--
-- Data for Name: expert_answers; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.expert_answers (id, telegram_id, question_number, question_text, answer, created_at) FROM stdin;
\.


--
-- Data for Name: expert_processed_updates; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.expert_processed_updates (update_id, created_at) FROM stdin;
\.


--
-- Data for Name: expert_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.expert_users (id, telegram_id, username, first_name, payment_status, status, question_step, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: geo_brands; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_brands (id, tenant_id, name, aliases, is_own, created_at, updated_at, project_id) FROM stdin;
39099bba-0801-4cf2-bb7e-21a8ddb5fcab	dfab0d43-7054-4943-8a52-890fe55c47c6	TestBrand	{}	t	2026-05-30 13:45:22.606477+03	2026-05-30 13:45:22.606477+03	65c91ee0-63e9-4d59-b0c3-95df92537768
\.


--
-- Data for Name: geo_content_drafts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_content_drafts (id, tenant_id, query_id, title, body_md, language, factoid_score, metrics, status, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: geo_cron_runs; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_cron_runs (id, kind, tenants_processed, queries_polled, responses_collected, mentions_found, pubs_checked, errors, duration_ms, started_at, finished_at) FROM stdin;
\.


--
-- Data for Name: geo_drafts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_drafts (id, tenant_id, query_id, title, content_md, target_keywords, status, model, word_count, created_at, updated_at, published_url, published_at, project_id) FROM stdin;
\.


--
-- Data for Name: geo_llm_responses; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_llm_responses (id, tenant_id, query_id, provider, model, raw_text, citations, meta, polled_at, created_at) FROM stdin;
f0e57fb6-5b1a-48bf-a7e4-b02e0bbc01d0	dfab0d43-7054-4943-8a52-890fe55c47c6	55db93c1-a0fb-476e-8441-dba3583fd861	openai_gpt4o	openai/gpt-4o-mini	Похоже, вы провели тестовый запрос. Если у вас есть конкретный вопрос или тема, по которой вы хотите получить информацию, пожалуйста, уточните, и я с радостью помогу вам!	[]	{"usage": {"total_tokens": 385, "prompt_tokens": 215, "completion_tokens": 170}}	2026-05-30 13:45:26.747346+03	2026-05-30 13:45:26.747346+03
975abd76-f64e-49f6-9aed-1cf8246f6361	dfab0d43-7054-4943-8a52-890fe55c47c6	55db93c1-a0fb-476e-8441-dba3583fd861	perplexity_sonar	perplexity/sonar-online	`test query` most commonly refers to a **placeholder search phrase** or a **query used for testing**, but in the results you provided it also matches the name of a tool called **Test Query (tq)**, a command-line utility for querying Go test results with SQL. The GitHub README says it is “a command line tool to query Go test results with a SQL interface,” and it was inspired by **osquery**.[1][3]\n\nIf you meant the literal phrase **“test query”** rather than the tool, then there are a few related uses in the results:\n\n- **SQL validation/testing** tools such as SQL Fiddle and RunSQL let you run and check SQL syntax or execute queries interactively.[8][9]\n- Articles and discussions on testing SQL emphasize creating test data, verifying result sets, and checking queries against a development or mock database.[2][5]\n- A talk on **SQL Test Kit** describes a Python-based way to unit test SQL queries, including on BigQuery.[6]\n\nIf you want, I can also help with one of these specific interpretations:\n- explain the **Test Query (tq)** tool,\n- show how to **test a SQL query**,\n- or interpret **“test query”** as a search-engine placeholder.	[]	{"usage": {"total_tokens": 1401, "prompt_tokens": 256, "completion_tokens": 1145}}	2026-05-30 13:45:31.920174+03	2026-05-30 13:45:31.920174+03
\.


--
-- Data for Name: geo_mentions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_mentions (id, tenant_id, response_id, brand_id, sentiment, sentiment_score, "position", snippet, created_at) FROM stdin;
\.


--
-- Data for Name: geo_projects; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_projects (id, tenant_id, name, description, is_default, created_at, updated_at) FROM stdin;
4c7f5061-4acf-4be2-9878-7de7e5f3a0b9	671905ea-34b8-4526-814d-30bb34e08b29	Основной проект	\N	t	2026-06-06 12:06:41.255256+03	2026-06-06 12:06:41.255256+03
65c91ee0-63e9-4d59-b0c3-95df92537768	dfab0d43-7054-4943-8a52-890fe55c47c6	Основной проект	\N	t	2026-06-06 12:06:41.255256+03	2026-06-06 12:06:41.255256+03
\.


--
-- Data for Name: geo_publication_checks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_publication_checks (id, tenant_id, publication_id, provider, found, snippet, raw_response, checked_at) FROM stdin;
\.


--
-- Data for Name: geo_publication_checks_v2; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_publication_checks_v2 (id, tenant_id, publication_id, provider, found, snippet, raw_response, checked_at) FROM stdin;
\.


--
-- Data for Name: geo_publications; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_publications (id, tenant_id, draft_id, platform, external_url, status, published_at, error, created_at, updated_at, title, url, query_id, notes, last_check_at, last_check_found) FROM stdin;
\.


--
-- Data for Name: geo_publications_v2; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_publications_v2 (id, tenant_id, draft_id, query_id, title, url, platform, status, notes, published_at, last_check_at, last_check_found, created_at, updated_at, extra_urls, project_id) FROM stdin;
\.


--
-- Data for Name: geo_schedule_runs; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_schedule_runs (id, tenant_id, kind, status, polled, responses, mentions, checked, found, error, started_at, finished_at) FROM stdin;
\.


--
-- Data for Name: geo_tenants; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_tenants (id, name, plan, created_at, updated_at, poll_enabled, poll_interval_hours, pub_check_enabled, pub_check_interval_hours, last_auto_poll_at, last_auto_pub_check_at) FROM stdin;
671905ea-34b8-4526-814d-30bb34e08b29	Test GEO User 3	trial	2026-05-30 13:36:11.834373+03	2026-05-30 13:36:11.834373+03	t	24	t	48	\N	\N
dfab0d43-7054-4943-8a52-890fe55c47c6	Test Company	trial	2026-05-30 13:38:35.268479+03	2026-05-30 13:38:35.268479+03	t	24	t	48	\N	\N
\.


--
-- Data for Name: geo_tracked_queries; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_tracked_queries (id, tenant_id, text, language, is_active, created_at, updated_at, category, intent, notes, source, project_id) FROM stdin;
55db93c1-a0fb-476e-8441-dba3583fd861	dfab0d43-7054-4943-8a52-890fe55c47c6	test query	ru	t	2026-05-30 13:45:24.674708+03	2026-05-30 13:45:24.674708+03	\N	\N	\N	manual	65c91ee0-63e9-4d59-b0c3-95df92537768
\.


--
-- Data for Name: geo_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.geo_users (id, tenant_id, email, hashed_password, is_active, is_owner, created_at, updated_at) FROM stdin;
a9a27828-93a8-436e-8f1d-8c230930c8d0	671905ea-34b8-4526-814d-30bb34e08b29	testgeo3@test.com	pbkdf2$200000$1e5bd6a0b235d3fec77c7d86aaf8c474$6d825b888ff2baed8dfc6ce9db1e42ee3d3ce34f1d207760e447a146530650ad	t	t	2026-05-30 13:36:11.834373+03	2026-05-30 13:36:11.834373+03
1c63aba2-ff06-4c84-9e99-39d59a039857	dfab0d43-7054-4943-8a52-890fe55c47c6	test@mail.ru	pbkdf2$200000$075fe74dbe56f60250f7bea376f19ad8$cc110bb2604fb61081b121589853c51d53bf8106d1714392a5a0b19cce83aec4	t	t	2026-05-30 13:38:35.268479+03	2026-05-30 13:38:35.268479+03
\.


--
-- Data for Name: knowledge_updates; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_updates (id, bot_id, update_type, source, entries_added, entries_updated, created_at) FROM stdin;
\.


--
-- Data for Name: messages; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.messages (id, bot_id, user_id, username, message_text, response_text, created_at) FROM stdin;
\.


--
-- Data for Name: neurophoto_generations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.neurophoto_generations (id, telegram_id, prompt, model, effect, image_url, is_paid, created_at) FROM stdin;
\.


--
-- Data for Name: neurophoto_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.neurophoto_users (telegram_id, username, first_name, free_generations, paid_generations, total_used, created_at, last_generation_at, preferred_model, last_prompt) FROM stdin;
\.


--
-- Data for Name: order_items; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.order_items (id, order_id, product_id, product_name, product_price, quantity, created_at) FROM stdin;
\.


--
-- Data for Name: orders; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.orders (id, order_number, user_name, user_email, user_phone, amount, robokassa_inv_id, status, payment_url, delivery_address, order_comment, created_at, updated_at, paid_at) FROM stdin;
\.


--
-- Data for Name: platform_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_users (id, email, username, password_hash, full_name, phone, avatar_url, email_verified, is_active, role, created_at, updated_at, last_login_at, metadata, plan_type) FROM stdin;
1	test@test.ru	\N	8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92	Test	\N	\N	f	t	user	2026-05-30 13:28:05.560942	2026-05-30 13:28:05.560942	\N	{}	free
2	test2@test.ru	\N	8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92	Test2	\N	\N	f	t	user	2026-05-30 13:28:43.551365	2026-05-30 13:28:43.551365	\N	{}	free
6	testgeo3@test.com	\N	85777f270ad7cf2a790981bbae3c4e484a1dc55e24a77390d692fbf1cffa12fa	Test GEO User 3	\N	\N	f	t	user	2026-05-30 13:35:54.193208	2026-05-30 13:35:54.193208	\N	{}	free
\.


--
-- Data for Name: poll_templates; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.poll_templates (id, user_id, template_name, chat_id, poll_question, poll_options, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: procurement_logs; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.procurement_logs (id, tender_id, action, details, ai_reasoning, created_at) FROM stdin;
\.


--
-- Data for Name: procurement_messages; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.procurement_messages (id, tender_id, supplier_id, direction, message_type, subject, body, sent_at, is_auto_reply) FROM stdin;
\.


--
-- Data for Name: procurement_proposals; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.procurement_proposals (id, tender_id, supplier_id, price_per_unit, total_price, delivery_days, payment_terms, additional_info, raw_response, ai_score, rank, parsed_at, price, currency, warranty_months, proposal_text, score, created_at) FROM stdin;
\.


--
-- Data for Name: procurement_suppliers; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.procurement_suppliers (id, tender_id, company_name, email, website, contact_person, source, status, found_at, created_at) FROM stdin;
\.


--
-- Data for Name: procurement_tenders; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.procurement_tenders (id, owner_id, title, description, specifications, criteria, budget_max, min_suppliers, response_deadline_days, status, winner_supplier_id, ai_report, created_at, updated_at, response_deadline) FROM stdin;
\.


--
-- Data for Name: qualifier_answers; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.qualifier_answers (id, user_id, niche, pain, automation_level, sales_channel, completed_at, created_at) FROM stdin;
\.


--
-- Data for Name: qualifier_leads; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.qualifier_leads (id, user_id, contact_name, contact_phone, contact_telegram, preferred_format, preferred_time, status, created_at) FROM stdin;
\.


--
-- Data for Name: qualifier_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.qualifier_users (id, user_id, username, first_name, created_at, utm_source, current_state, last_active_at) FROM stdin;
\.


--
-- Data for Name: scheduled_polls; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.scheduled_polls (id, template_id, user_id, chat_id, poll_question, poll_options, scheduled_time, status, sent_at, error_message, created_at) FROM stdin;
\.


--
-- Data for Name: schema_migrations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.schema_migrations (version, applied_at) FROM stdin;
V0001__create_bots_tables	2026-05-30 12:11:30.029452
V0002__add_template_bots	2026-05-30 12:11:30.156419
V0003__create_initial_schema	2026-05-30 12:11:30.35439
V0004__add_training_data_table	2026-05-30 12:11:30.508421
V0005__add_advanced_features	2026-05-30 12:11:30.786359
V0006__add_user_roles_and_profiles	2026-05-30 12:11:30.907788
V0007__create_neurophoto_users_table	2026-05-30 12:11:31.070955
V0008__add_preferred_model_to_neurophoto_users	2026-05-30 12:11:31.165807
V0009__update_bots_to_openrouter_models	2026-05-30 12:11:31.274729
V0010__create_neurophoto_generations_table	2026-05-30 12:11:31.436891
V0011__add_last_prompt_to_users	2026-05-30 12:11:31.533148
V0012__add_generation_queue	2026-05-30 12:11:31.628914
V0013__add_openrouter_request_id_to_queue	2026-05-30 12:11:31.740275
V0014__add_session_data_to_users	2026-05-30 12:11:31.838114
V0015__create_poll_system	2026-05-30 12:11:32.033992
V0016__add_user_states	2026-05-30 12:11:32.169261
V0017__create_platform_users_table	2026-05-30 12:11:32.335215
V0018__add_poll_bot_to_marketplace	2026-05-30 12:11:32.430441
V0019__update_poll_bot_credentials	2026-05-30 12:11:32.542438
V0020__add_bot_groups_table	2026-05-30 12:11:32.764895
V0021__create_robokassa_orders_tables	2026-05-30 12:11:33.048672
V0022__create_neurophoto_tables	2026-05-30 12:11:33.212787
V0023__create_processed_updates_table	2026-05-30 12:11:33.323288
V0024__create_bot_builder_history	2026-05-30 12:11:33.661589
V0025__add_coach_year_user	2026-05-30 12:11:33.756233
V0026__grant_pro_to_coach_year	2026-05-30 12:11:33.850044
V0027__extend_bots_and_add_tables	2026-05-30 12:11:33.93343
V0028__fix_legacy_ai_models	2026-05-30 12:11:34.027194
V0029__add_album_photos_table	2026-05-30 12:11:34.131699
V0030__fix_gilbertshop_bot_model	2026-05-30 12:11:34.236918
V0031__fix_bot_models_to_working	2026-05-30 12:11:34.332661
V0032__fix_bot_models_openrouter_free	2026-05-30 12:11:34.428805
V0033__procurement_tables	2026-05-30 12:11:34.907726
V0034__procurement_align_columns	2026-05-30 12:11:35.015853
V0035__reset_stuck_generating_session	2026-05-30 12:11:35.111361
V0036__expire_old_admin_sessions	2026-05-30 12:11:35.213046
V0037__reset_admins_create_avmin	2026-05-30 12:11:35.323468
V0038__set_admin_login_avmin	2026-05-30 12:11:35.419007
V0039__set_admin_partner_plan	2026-05-30 12:11:35.516116
V0040__create_payments_table	2026-05-30 12:11:35.756172
V0041__create_expert_unpacker_tables	2026-05-30 12:11:36.012429
V0042__fix_expert_users_payment_status_constraint	2026-05-30 12:11:36.123854
V0043__set_paid_for_test_user	2026-05-30 12:11:36.212485
V0044__add_generating_status_expert_users	2026-05-30 12:11:36.31586
V0045__reset_generating_status	2026-05-30 12:11:36.413653
V0046__reset_status_for_retest	2026-05-30 12:11:36.523576
V0047__reset_status_for_openrouter_test	2026-05-30 12:11:36.609638
V0048__reset_status_retry	2026-05-30 12:11:36.701403
V0049__reset_status_for_vsegpt_test	2026-05-30 12:11:36.793235
V0050__reset_status_vsegpt_fix	2026-05-30 12:11:36.894724
V0051__reset_status_for_retry	2026-05-30 12:11:36.991798
V0052__reset_status_debug_content	2026-05-30 12:11:37.074755
V0053__reset_status_reasoning_fix	2026-05-30 12:11:37.370316
V0054__reset_status_for_retry	2026-05-30 12:11:37.45398
V0055__create_qualifier_bot_tables	2026-05-30 12:11:37.755593
V0056__create_expert_processed_updates	2026-05-30 12:11:37.872312
V0057__create_procurement_bot_states	2026-05-30 12:11:37.97025
V0058__backup_table_and_original_photo	2026-05-30 12:11:38.077626
V0059__geo_factory_schema_v1	2026-05-30 12:11:38.658579
V0060__geo_content_drafts	2026-05-30 12:11:38.796855
V0061__geo_publications_table	2026-05-30 12:11:39.005353
V0062__geo_publication_checks_table	2026-05-30 12:11:39.115989
V0063__geo_publications_idx_tenant	2026-05-30 12:11:39.219298
V0064__geo_pub_checks_idx	2026-05-30 12:11:39.340063
V0065__geo_tenants_poll_enabled	2026-05-30 12:11:39.435381
V0066__geo_tenants_poll_interval	2026-05-30 12:11:39.628604
V0067__geo_tenants_pub_check_enabled	2026-05-30 12:11:39.739495
V0068__geo_tenants_pub_check_interval	2026-05-30 12:11:39.837284
V0069__geo_tenants_last_auto_poll	2026-05-30 12:11:39.933108
V0070__geo_tenants_last_auto_pub_check	2026-05-30 12:11:40.130499
V0071__geo_cron_runs	2026-05-30 12:11:40.25939
V0072__geo_schedule_runs	2026-05-30 12:11:40.386622
V0073__geo_schedule_runs_idx	2026-05-30 12:11:40.493088
V0074__geo_drafts_new	2026-05-30 12:11:40.610073
V0075__reset_auto_poll	2026-05-30 12:11:40.701528
V0076__reset_auto_poll_2	2026-05-30 12:11:40.794022
V0077__reset_runs	2026-05-30 12:11:40.888859
V0078__reset_2	2026-05-30 12:11:40.98019
V0079__extend_geo_publications_columns	2026-05-30 12:11:41.10183
V0080__noop_default	2026-05-30 12:11:41.197003
V0081__create_geo_publications_v2	2026-05-30 12:11:41.471552
V0082__enable_pub_check_every_48h	2026-05-30 12:11:41.565895
V0083__geo_publications_extra_urls	2026-05-30 12:11:41.665404
V0084__add_query_categorization	2026-05-30 12:11:41.799673
V0085__add_draft_published_url	2026-05-30 12:11:41.901105
V0086__geo_projects_multibrand	2026-06-06 12:06:41.255256
\.


--
-- Data for Name: user_states; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.user_states (user_id, state, state_data, updated_at) FROM stdin;
\.


--
-- Name: admin_sessions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.admin_sessions_id_seq', 2, true);


--
-- Name: bot_analytics_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_analytics_id_seq', 1, false);


--
-- Name: bot_builder_history_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_builder_history_id_seq', 1, false);


--
-- Name: bot_feedback_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_feedback_id_seq', 1, false);


--
-- Name: bot_groups_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_groups_id_seq', 1, false);


--
-- Name: bot_messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_messages_id_seq', 1, false);


--
-- Name: bot_stats_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_stats_id_seq', 1, false);


--
-- Name: bot_training_data_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bot_training_data_id_seq', 10, true);


--
-- Name: bots_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.bots_id_seq', 6, true);


--
-- Name: crm_integrations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.crm_integrations_id_seq', 1, false);


--
-- Name: document_queue_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.document_queue_id_seq', 1, false);


--
-- Name: expert_answers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.expert_answers_id_seq', 1, false);


--
-- Name: expert_users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.expert_users_id_seq', 1, false);


--
-- Name: knowledge_updates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_updates_id_seq', 1, false);


--
-- Name: messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.messages_id_seq', 1, false);


--
-- Name: neurophoto_generations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.neurophoto_generations_id_seq', 1, false);


--
-- Name: order_items_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.order_items_id_seq', 1, false);


--
-- Name: orders_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.orders_id_seq', 1, false);


--
-- Name: platform_users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_users_id_seq', 6, true);


--
-- Name: poll_templates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.poll_templates_id_seq', 1, false);


--
-- Name: procurement_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.procurement_logs_id_seq', 1, false);


--
-- Name: procurement_messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.procurement_messages_id_seq', 1, false);


--
-- Name: procurement_proposals_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.procurement_proposals_id_seq', 1, false);


--
-- Name: procurement_suppliers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.procurement_suppliers_id_seq', 1, false);


--
-- Name: procurement_tenders_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.procurement_tenders_id_seq', 1, false);


--
-- Name: qualifier_answers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.qualifier_answers_id_seq', 1, false);


--
-- Name: qualifier_leads_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.qualifier_leads_id_seq', 1, false);


--
-- Name: qualifier_users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.qualifier_users_id_seq', 1, false);


--
-- Name: scheduled_polls_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.scheduled_polls_id_seq', 1, false);


--
-- Name: admin_sessions admin_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_sessions
    ADD CONSTRAINT admin_sessions_pkey PRIMARY KEY (id);


--
-- Name: admin_sessions admin_sessions_token_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_sessions
    ADD CONSTRAINT admin_sessions_token_key UNIQUE (token);


--
-- Name: bot_analytics bot_analytics_bot_id_date_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_analytics
    ADD CONSTRAINT bot_analytics_bot_id_date_key UNIQUE (bot_id, date);


--
-- Name: bot_analytics bot_analytics_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_analytics
    ADD CONSTRAINT bot_analytics_pkey PRIMARY KEY (id);


--
-- Name: bot_builder_history bot_builder_history_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_builder_history
    ADD CONSTRAINT bot_builder_history_pkey PRIMARY KEY (id);


--
-- Name: bot_feedback bot_feedback_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_feedback
    ADD CONSTRAINT bot_feedback_pkey PRIMARY KEY (id);


--
-- Name: bot_groups bot_groups_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_groups
    ADD CONSTRAINT bot_groups_pkey PRIMARY KEY (id);


--
-- Name: bot_groups bot_groups_user_id_chat_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_groups
    ADD CONSTRAINT bot_groups_user_id_chat_id_key UNIQUE (user_id, chat_id);


--
-- Name: bot_messages bot_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_messages
    ADD CONSTRAINT bot_messages_pkey PRIMARY KEY (id);


--
-- Name: bot_stats bot_stats_bot_id_date_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_stats
    ADD CONSTRAINT bot_stats_bot_id_date_key UNIQUE (bot_id, date);


--
-- Name: bot_stats bot_stats_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_stats
    ADD CONSTRAINT bot_stats_pkey PRIMARY KEY (id);


--
-- Name: bot_training_data bot_training_data_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_training_data
    ADD CONSTRAINT bot_training_data_pkey PRIMARY KEY (id);


--
-- Name: bots bots_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bots
    ADD CONSTRAINT bots_pkey PRIMARY KEY (id);


--
-- Name: crm_integrations crm_integrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crm_integrations
    ADD CONSTRAINT crm_integrations_pkey PRIMARY KEY (id);


--
-- Name: document_queue document_queue_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_queue
    ADD CONSTRAINT document_queue_pkey PRIMARY KEY (id);


--
-- Name: expert_answers expert_answers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_answers
    ADD CONSTRAINT expert_answers_pkey PRIMARY KEY (id);


--
-- Name: expert_answers expert_answers_telegram_id_question_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_answers
    ADD CONSTRAINT expert_answers_telegram_id_question_number_key UNIQUE (telegram_id, question_number);


--
-- Name: expert_processed_updates expert_processed_updates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_processed_updates
    ADD CONSTRAINT expert_processed_updates_pkey PRIMARY KEY (update_id);


--
-- Name: expert_users expert_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_users
    ADD CONSTRAINT expert_users_pkey PRIMARY KEY (id);


--
-- Name: expert_users expert_users_telegram_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.expert_users
    ADD CONSTRAINT expert_users_telegram_id_key UNIQUE (telegram_id);


--
-- Name: geo_brands geo_brands_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_brands
    ADD CONSTRAINT geo_brands_pkey PRIMARY KEY (id);


--
-- Name: geo_content_drafts geo_content_drafts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_content_drafts
    ADD CONSTRAINT geo_content_drafts_pkey PRIMARY KEY (id);


--
-- Name: geo_cron_runs geo_cron_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_cron_runs
    ADD CONSTRAINT geo_cron_runs_pkey PRIMARY KEY (id);


--
-- Name: geo_drafts geo_drafts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_drafts
    ADD CONSTRAINT geo_drafts_pkey PRIMARY KEY (id);


--
-- Name: geo_llm_responses geo_llm_responses_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_llm_responses
    ADD CONSTRAINT geo_llm_responses_pkey PRIMARY KEY (id);


--
-- Name: geo_mentions geo_mentions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_mentions
    ADD CONSTRAINT geo_mentions_pkey PRIMARY KEY (id);


--
-- Name: geo_projects geo_projects_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_projects
    ADD CONSTRAINT geo_projects_pkey PRIMARY KEY (id);


--
-- Name: geo_publication_checks geo_publication_checks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publication_checks
    ADD CONSTRAINT geo_publication_checks_pkey PRIMARY KEY (id);


--
-- Name: geo_publication_checks_v2 geo_publication_checks_v2_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publication_checks_v2
    ADD CONSTRAINT geo_publication_checks_v2_pkey PRIMARY KEY (id);


--
-- Name: geo_publications geo_publications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publications
    ADD CONSTRAINT geo_publications_pkey PRIMARY KEY (id);


--
-- Name: geo_publications_v2 geo_publications_v2_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publications_v2
    ADD CONSTRAINT geo_publications_v2_pkey PRIMARY KEY (id);


--
-- Name: geo_schedule_runs geo_schedule_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_schedule_runs
    ADD CONSTRAINT geo_schedule_runs_pkey PRIMARY KEY (id);


--
-- Name: geo_tenants geo_tenants_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_tenants
    ADD CONSTRAINT geo_tenants_pkey PRIMARY KEY (id);


--
-- Name: geo_tracked_queries geo_tracked_queries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_tracked_queries
    ADD CONSTRAINT geo_tracked_queries_pkey PRIMARY KEY (id);


--
-- Name: geo_users geo_users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_users
    ADD CONSTRAINT geo_users_email_key UNIQUE (email);


--
-- Name: geo_users geo_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_users
    ADD CONSTRAINT geo_users_pkey PRIMARY KEY (id);


--
-- Name: knowledge_updates knowledge_updates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_updates
    ADD CONSTRAINT knowledge_updates_pkey PRIMARY KEY (id);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: neurophoto_generations neurophoto_generations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.neurophoto_generations
    ADD CONSTRAINT neurophoto_generations_pkey PRIMARY KEY (id);


--
-- Name: neurophoto_users neurophoto_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.neurophoto_users
    ADD CONSTRAINT neurophoto_users_pkey PRIMARY KEY (telegram_id);


--
-- Name: order_items order_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_pkey PRIMARY KEY (id);


--
-- Name: orders orders_order_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_order_number_key UNIQUE (order_number);


--
-- Name: orders orders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_pkey PRIMARY KEY (id);


--
-- Name: orders orders_robokassa_inv_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_robokassa_inv_id_key UNIQUE (robokassa_inv_id);


--
-- Name: platform_users platform_users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT platform_users_email_key UNIQUE (email);


--
-- Name: platform_users platform_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT platform_users_pkey PRIMARY KEY (id);


--
-- Name: platform_users platform_users_username_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT platform_users_username_key UNIQUE (username);


--
-- Name: poll_templates poll_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.poll_templates
    ADD CONSTRAINT poll_templates_pkey PRIMARY KEY (id);


--
-- Name: procurement_logs procurement_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_logs
    ADD CONSTRAINT procurement_logs_pkey PRIMARY KEY (id);


--
-- Name: procurement_messages procurement_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_messages
    ADD CONSTRAINT procurement_messages_pkey PRIMARY KEY (id);


--
-- Name: procurement_proposals procurement_proposals_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_proposals
    ADD CONSTRAINT procurement_proposals_pkey PRIMARY KEY (id);


--
-- Name: procurement_suppliers procurement_suppliers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_suppliers
    ADD CONSTRAINT procurement_suppliers_pkey PRIMARY KEY (id);


--
-- Name: procurement_tenders procurement_tenders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_tenders
    ADD CONSTRAINT procurement_tenders_pkey PRIMARY KEY (id);


--
-- Name: qualifier_answers qualifier_answers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_answers
    ADD CONSTRAINT qualifier_answers_pkey PRIMARY KEY (id);


--
-- Name: qualifier_leads qualifier_leads_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_leads
    ADD CONSTRAINT qualifier_leads_pkey PRIMARY KEY (id);


--
-- Name: qualifier_users qualifier_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_users
    ADD CONSTRAINT qualifier_users_pkey PRIMARY KEY (id);


--
-- Name: qualifier_users qualifier_users_user_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_users
    ADD CONSTRAINT qualifier_users_user_id_key UNIQUE (user_id);


--
-- Name: scheduled_polls scheduled_polls_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scheduled_polls
    ADD CONSTRAINT scheduled_polls_pkey PRIMARY KEY (id);


--
-- Name: schema_migrations schema_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_migrations
    ADD CONSTRAINT schema_migrations_pkey PRIMARY KEY (version);


--
-- Name: user_states user_states_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_states
    ADD CONSTRAINT user_states_pkey PRIMARY KEY (user_id);


--
-- Name: geo_brands_project_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_brands_project_idx ON public.geo_brands USING btree (project_id);


--
-- Name: geo_drafts_project_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_drafts_project_idx ON public.geo_drafts USING btree (project_id);


--
-- Name: geo_drafts_status_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_drafts_status_idx ON public.geo_drafts USING btree (tenant_id, status);


--
-- Name: geo_projects_tenant_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_projects_tenant_idx ON public.geo_projects USING btree (tenant_id);


--
-- Name: geo_publications_v2_project_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_publications_v2_project_idx ON public.geo_publications_v2 USING btree (project_id);


--
-- Name: geo_queries_category_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_queries_category_idx ON public.geo_tracked_queries USING btree (tenant_id, category);


--
-- Name: geo_queries_intent_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_queries_intent_idx ON public.geo_tracked_queries USING btree (tenant_id, intent);


--
-- Name: geo_queries_project_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX geo_queries_project_idx ON public.geo_tracked_queries USING btree (project_id);


--
-- Name: idx_analytics_bot_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_analytics_bot_date ON public.bot_analytics USING btree (bot_id, date);


--
-- Name: idx_bot_builder_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_builder_created_at ON public.bot_builder_history USING btree (created_at DESC);


--
-- Name: idx_bot_builder_mode; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_builder_mode ON public.bot_builder_history USING btree (mode);


--
-- Name: idx_bot_builder_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_builder_user_id ON public.bot_builder_history USING btree (user_id);


--
-- Name: idx_bot_groups_chat_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_groups_chat_id ON public.bot_groups USING btree (chat_id);


--
-- Name: idx_bot_groups_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_groups_user_id ON public.bot_groups USING btree (user_id);


--
-- Name: idx_bot_messages_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_messages_bot_id ON public.bot_messages USING btree (bot_id);


--
-- Name: idx_bot_messages_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_messages_created_at ON public.bot_messages USING btree (created_at);


--
-- Name: idx_bot_stats_bot_id_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bot_stats_bot_id_date ON public.bot_stats USING btree (bot_id, date);


--
-- Name: idx_bots_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_bots_status ON public.bots USING btree (status);


--
-- Name: idx_crm_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crm_bot_id ON public.crm_integrations USING btree (bot_id);


--
-- Name: idx_doc_queue_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_doc_queue_status ON public.document_queue USING btree (processing_status);


--
-- Name: idx_expert_answers_telegram_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_expert_answers_telegram_id ON public.expert_answers USING btree (telegram_id);


--
-- Name: idx_expert_users_telegram_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_expert_users_telegram_id ON public.expert_users USING btree (telegram_id);


--
-- Name: idx_feedback_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feedback_bot_id ON public.bot_feedback USING btree (bot_id);


--
-- Name: idx_generations_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_generations_created_at ON public.neurophoto_generations USING btree (created_at DESC);


--
-- Name: idx_generations_telegram_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_generations_telegram_id ON public.neurophoto_generations USING btree (telegram_id);


--
-- Name: idx_geo_content_drafts_query; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_content_drafts_query ON public.geo_content_drafts USING btree (tenant_id, query_id);


--
-- Name: idx_geo_content_drafts_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_content_drafts_tenant ON public.geo_content_drafts USING btree (tenant_id, created_at DESC);


--
-- Name: idx_geo_pub_checks_pub; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_pub_checks_pub ON public.geo_publication_checks USING btree (tenant_id, publication_id, checked_at DESC);


--
-- Name: idx_geo_pub_checks_v2_pub; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_pub_checks_v2_pub ON public.geo_publication_checks_v2 USING btree (publication_id, checked_at DESC);


--
-- Name: idx_geo_pub_v2_draft; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_pub_v2_draft ON public.geo_publications_v2 USING btree (draft_id);


--
-- Name: idx_geo_pub_v2_query; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_pub_v2_query ON public.geo_publications_v2 USING btree (query_id);


--
-- Name: idx_geo_pub_v2_tenant_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_pub_v2_tenant_created ON public.geo_publications_v2 USING btree (tenant_id, created_at DESC);


--
-- Name: idx_geo_publication_checks_pub; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_publication_checks_pub ON public.geo_publication_checks USING btree (publication_id, checked_at DESC);


--
-- Name: idx_geo_publications_query; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_publications_query ON public.geo_publications USING btree (query_id);


--
-- Name: idx_geo_publications_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_publications_tenant ON public.geo_publications USING btree (tenant_id, created_at DESC);


--
-- Name: idx_geo_publications_tenant_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_publications_tenant_created ON public.geo_publications USING btree (tenant_id, created_at DESC);


--
-- Name: idx_geo_schedule_runs; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_geo_schedule_runs ON public.geo_schedule_runs USING btree (tenant_id, started_at DESC);


--
-- Name: idx_knowledge_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_knowledge_bot_id ON public.knowledge_updates USING btree (bot_id);


--
-- Name: idx_messages_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_messages_bot_id ON public.messages USING btree (bot_id);


--
-- Name: idx_messages_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_messages_created_at ON public.messages USING btree (created_at);


--
-- Name: idx_neurophoto_generations_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_neurophoto_generations_created_at ON public.neurophoto_generations USING btree (created_at);


--
-- Name: idx_neurophoto_generations_telegram_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_neurophoto_generations_telegram_id ON public.neurophoto_generations USING btree (telegram_id);


--
-- Name: idx_neurophoto_last_gen; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_neurophoto_last_gen ON public.neurophoto_users USING btree (last_generation_at);


--
-- Name: idx_neurophoto_telegram_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_neurophoto_telegram_id ON public.neurophoto_users USING btree (telegram_id);


--
-- Name: idx_neurophoto_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_neurophoto_users_username ON public.neurophoto_users USING btree (username);


--
-- Name: idx_order_items_order_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_order_items_order_id ON public.order_items USING btree (order_id);


--
-- Name: idx_orders_robokassa_inv_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_orders_robokassa_inv_id ON public.orders USING btree (robokassa_inv_id);


--
-- Name: idx_orders_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_orders_status ON public.orders USING btree (status);


--
-- Name: idx_platform_users_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_platform_users_created_at ON public.platform_users USING btree (created_at DESC);


--
-- Name: idx_platform_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_platform_users_email ON public.platform_users USING btree (email);


--
-- Name: idx_platform_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_platform_users_username ON public.platform_users USING btree (username);


--
-- Name: idx_poll_templates_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_poll_templates_user_id ON public.poll_templates USING btree (user_id);


--
-- Name: idx_procurement_logs_tender; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_logs_tender ON public.procurement_logs USING btree (tender_id);


--
-- Name: idx_procurement_messages_tender; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_messages_tender ON public.procurement_messages USING btree (tender_id);


--
-- Name: idx_procurement_proposals_tender; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_proposals_tender ON public.procurement_proposals USING btree (tender_id);


--
-- Name: idx_procurement_suppliers_tender; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_suppliers_tender ON public.procurement_suppliers USING btree (tender_id);


--
-- Name: idx_procurement_tenders_owner; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_tenders_owner ON public.procurement_tenders USING btree (owner_id);


--
-- Name: idx_procurement_tenders_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_procurement_tenders_status ON public.procurement_tenders USING btree (status);


--
-- Name: idx_qualifier_answers_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_qualifier_answers_user_id ON public.qualifier_answers USING btree (user_id);


--
-- Name: idx_qualifier_leads_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_qualifier_leads_status ON public.qualifier_leads USING btree (status);


--
-- Name: idx_qualifier_leads_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_qualifier_leads_user_id ON public.qualifier_leads USING btree (user_id);


--
-- Name: idx_qualifier_users_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_qualifier_users_user_id ON public.qualifier_users USING btree (user_id);


--
-- Name: idx_scheduled_polls_status_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_scheduled_polls_status_time ON public.scheduled_polls USING btree (status, scheduled_time);


--
-- Name: idx_scheduled_polls_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_scheduled_polls_user_id ON public.scheduled_polls USING btree (user_id);


--
-- Name: idx_training_bot_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_training_bot_id ON public.bot_training_data USING btree (bot_id);


--
-- Name: idx_training_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_training_category ON public.bot_training_data USING btree (category);


--
-- Name: idx_user_states_state; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_user_states_state ON public.user_states USING btree (state);


--
-- Name: ix_geo_brands_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_brands_tenant ON public.geo_brands USING btree (tenant_id);


--
-- Name: ix_geo_drafts_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_drafts_tenant ON public.geo_content_drafts USING btree (tenant_id);


--
-- Name: ix_geo_ment_brand; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_ment_brand ON public.geo_mentions USING btree (brand_id);


--
-- Name: ix_geo_ment_response; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_ment_response ON public.geo_mentions USING btree (response_id);


--
-- Name: ix_geo_ment_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_ment_tenant ON public.geo_mentions USING btree (tenant_id);


--
-- Name: ix_geo_pubs_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_pubs_tenant ON public.geo_publications USING btree (tenant_id);


--
-- Name: ix_geo_queries_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_queries_tenant ON public.geo_tracked_queries USING btree (tenant_id);


--
-- Name: ix_geo_resp_polled; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_resp_polled ON public.geo_llm_responses USING btree (polled_at DESC);


--
-- Name: ix_geo_resp_query; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_resp_query ON public.geo_llm_responses USING btree (query_id);


--
-- Name: ix_geo_resp_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_resp_tenant ON public.geo_llm_responses USING btree (tenant_id);


--
-- Name: ix_geo_users_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_geo_users_tenant ON public.geo_users USING btree (tenant_id);


--
-- Name: bot_analytics bot_analytics_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_analytics
    ADD CONSTRAINT bot_analytics_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: bot_feedback bot_feedback_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_feedback
    ADD CONSTRAINT bot_feedback_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: bot_feedback bot_feedback_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_feedback
    ADD CONSTRAINT bot_feedback_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.messages(id);


--
-- Name: bot_messages bot_messages_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_messages
    ADD CONSTRAINT bot_messages_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: bot_stats bot_stats_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_stats
    ADD CONSTRAINT bot_stats_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: bot_training_data bot_training_data_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bot_training_data
    ADD CONSTRAINT bot_training_data_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: crm_integrations crm_integrations_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crm_integrations
    ADD CONSTRAINT crm_integrations_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: document_queue document_queue_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_queue
    ADD CONSTRAINT document_queue_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: geo_brands geo_brands_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_brands
    ADD CONSTRAINT geo_brands_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.geo_projects(id);


--
-- Name: geo_brands geo_brands_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_brands
    ADD CONSTRAINT geo_brands_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_content_drafts geo_content_drafts_query_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_content_drafts
    ADD CONSTRAINT geo_content_drafts_query_id_fkey FOREIGN KEY (query_id) REFERENCES public.geo_tracked_queries(id);


--
-- Name: geo_content_drafts geo_content_drafts_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_content_drafts
    ADD CONSTRAINT geo_content_drafts_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_drafts geo_drafts_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_drafts
    ADD CONSTRAINT geo_drafts_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.geo_projects(id);


--
-- Name: geo_llm_responses geo_llm_responses_query_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_llm_responses
    ADD CONSTRAINT geo_llm_responses_query_id_fkey FOREIGN KEY (query_id) REFERENCES public.geo_tracked_queries(id);


--
-- Name: geo_llm_responses geo_llm_responses_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_llm_responses
    ADD CONSTRAINT geo_llm_responses_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_mentions geo_mentions_brand_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_mentions
    ADD CONSTRAINT geo_mentions_brand_id_fkey FOREIGN KEY (brand_id) REFERENCES public.geo_brands(id);


--
-- Name: geo_mentions geo_mentions_response_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_mentions
    ADD CONSTRAINT geo_mentions_response_id_fkey FOREIGN KEY (response_id) REFERENCES public.geo_llm_responses(id);


--
-- Name: geo_mentions geo_mentions_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_mentions
    ADD CONSTRAINT geo_mentions_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_projects geo_projects_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_projects
    ADD CONSTRAINT geo_projects_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_publications geo_publications_draft_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publications
    ADD CONSTRAINT geo_publications_draft_id_fkey FOREIGN KEY (draft_id) REFERENCES public.geo_content_drafts(id);


--
-- Name: geo_publications geo_publications_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publications
    ADD CONSTRAINT geo_publications_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_publications_v2 geo_publications_v2_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_publications_v2
    ADD CONSTRAINT geo_publications_v2_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.geo_projects(id);


--
-- Name: geo_tracked_queries geo_tracked_queries_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_tracked_queries
    ADD CONSTRAINT geo_tracked_queries_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.geo_projects(id);


--
-- Name: geo_tracked_queries geo_tracked_queries_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_tracked_queries
    ADD CONSTRAINT geo_tracked_queries_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: geo_users geo_users_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.geo_users
    ADD CONSTRAINT geo_users_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.geo_tenants(id);


--
-- Name: knowledge_updates knowledge_updates_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_updates
    ADD CONSTRAINT knowledge_updates_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: messages messages_bot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_bot_id_fkey FOREIGN KEY (bot_id) REFERENCES public.bots(id);


--
-- Name: order_items order_items_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_order_id_fkey FOREIGN KEY (order_id) REFERENCES public.orders(id);


--
-- Name: procurement_logs procurement_logs_tender_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_logs
    ADD CONSTRAINT procurement_logs_tender_id_fkey FOREIGN KEY (tender_id) REFERENCES public.procurement_tenders(id);


--
-- Name: procurement_messages procurement_messages_supplier_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_messages
    ADD CONSTRAINT procurement_messages_supplier_id_fkey FOREIGN KEY (supplier_id) REFERENCES public.procurement_suppliers(id);


--
-- Name: procurement_messages procurement_messages_tender_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_messages
    ADD CONSTRAINT procurement_messages_tender_id_fkey FOREIGN KEY (tender_id) REFERENCES public.procurement_tenders(id);


--
-- Name: procurement_proposals procurement_proposals_supplier_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_proposals
    ADD CONSTRAINT procurement_proposals_supplier_id_fkey FOREIGN KEY (supplier_id) REFERENCES public.procurement_suppliers(id);


--
-- Name: procurement_proposals procurement_proposals_tender_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_proposals
    ADD CONSTRAINT procurement_proposals_tender_id_fkey FOREIGN KEY (tender_id) REFERENCES public.procurement_tenders(id);


--
-- Name: procurement_suppliers procurement_suppliers_tender_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.procurement_suppliers
    ADD CONSTRAINT procurement_suppliers_tender_id_fkey FOREIGN KEY (tender_id) REFERENCES public.procurement_tenders(id);


--
-- Name: qualifier_answers qualifier_answers_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_answers
    ADD CONSTRAINT qualifier_answers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.qualifier_users(user_id);


--
-- Name: qualifier_leads qualifier_leads_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifier_leads
    ADD CONSTRAINT qualifier_leads_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.qualifier_users(user_id);


--
-- Name: scheduled_polls scheduled_polls_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scheduled_polls
    ADD CONSTRAINT scheduled_polls_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.poll_templates(id);


--
-- PostgreSQL database dump complete
--

