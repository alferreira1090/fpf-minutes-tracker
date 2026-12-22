CREATE SCHEMA fpf_member;

CREATE TABLE fpf_member.memberships (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL CHECK (email <> '' AND email = lower(btrim(email))),
    status text NOT NULL DEFAULT 'sending'
        CHECK (status IN ('sending', 'pending', 'active', 'cancelled', 'revoked', 'expired')),
    expires_at timestamptz NOT NULL,
    provider_id text,
    issuer text,
    subject text,
    UNIQUE (issuer, subject),
    CHECK (status NOT IN ('pending', 'active', 'revoked') OR provider_id IS NOT NULL),
    CHECK ((issuer IS NULL) = (subject IS NULL)),
    CHECK ((status IN ('active', 'revoked')) = (issuer IS NOT NULL))
);
CREATE UNIQUE INDEX memberships_live_email ON fpf_member.memberships (email)
    WHERE status IN ('sending', 'pending', 'active');

CREATE TABLE fpf_member.club_grants (
    member_id bigint NOT NULL REFERENCES fpf_member.memberships(id) ON DELETE CASCADE,
    club_id bigint NOT NULL REFERENCES public.clubs(id),
    PRIMARY KEY (member_id, club_id)
);

CREATE TABLE fpf_member.sessions (
    digest text PRIMARY KEY,
    member_id bigint NOT NULL REFERENCES fpf_member.memberships(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX sessions_member ON fpf_member.sessions(member_id);

CREATE FUNCTION fpf_member.open_session(p_issuer text, p_subject text, p_email text,
                                       p_invitation_id bigint, p_digest text, p_expires_at timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    v_member bigint;
    v_status text;
BEGIN
    IF p_expires_at <= clock_timestamp() THEN
        RETURN false;
    END IF;

    -- Serialize with cancellation, revocation and concurrent use of an invitation.
    SELECT id, status INTO v_member, v_status FROM fpf_member.memberships
        WHERE issuer = p_issuer AND subject = p_subject FOR UPDATE;
    IF NOT FOUND AND p_email IS NOT NULL AND p_invitation_id IS NOT NULL THEN
        SELECT id, status INTO v_member, v_status FROM fpf_member.memberships
            WHERE id = p_invitation_id AND email = lower(btrim(p_email)) AND status = 'pending' FOR UPDATE;
        IF NOT FOUND THEN
            -- Another callback may just have bound this same identity while we were waiting.
            SELECT id, status INTO v_member, v_status FROM fpf_member.memberships
                WHERE issuer = p_issuer AND subject = p_subject FOR UPDATE;
        END IF;
    END IF;
    IF v_status IS NULL OR v_status NOT IN ('pending', 'active') OR p_expires_at <= clock_timestamp() THEN
        RETURN false;
    END IF;

    BEGIN
        IF v_status = 'pending' THEN
            UPDATE fpf_member.memberships SET status = 'active', issuer = p_issuer, subject = p_subject
                WHERE id = v_member AND expires_at > clock_timestamp();
            IF NOT FOUND THEN
                RETURN false;
            END IF;
        END IF;
        DELETE FROM fpf_member.sessions WHERE member_id = v_member AND expires_at <= clock_timestamp();
        INSERT INTO fpf_member.sessions(digest, member_id, expires_at) VALUES (p_digest, v_member, p_expires_at);
    EXCEPTION WHEN unique_violation THEN
        -- A duplicate identity or session must not consume the invitation.
        RETURN false;
    END;
    RETURN true;
END;
$$;

CREATE FUNCTION fpf_member.session_member(p_digest text)
RETURNS bigint LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.id FROM fpf_member.sessions s JOIN fpf_member.memberships m ON m.id = s.member_id
    WHERE s.digest = p_digest AND s.expires_at > statement_timestamp() AND m.status = 'active';
$$;

CREATE FUNCTION fpf_member.close_session(p_digest text)
RETURNS void LANGUAGE sql STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    DELETE FROM fpf_member.sessions WHERE digest = p_digest;
$$;

-- Only these per-member statistics projections can read through to the original facts.
CREATE FUNCTION fpf_member.active_clubs(p_member_id bigint)
RETURNS TABLE (club_id bigint) LANGUAGE sql STABLE AS $$
    SELECT g.club_id FROM fpf_member.club_grants g JOIN fpf_member.memberships m ON m.id = g.member_id
    WHERE m.id = p_member_id AND m.status = 'active';
$$;

CREATE FUNCTION fpf_member.clubs(p_member_id bigint)
RETURNS TABLE (id bigint, name text, matches bigint, last_update text, leagues bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.id, c.name, count(m.id), max(m.uploaded_at), count(DISTINCT m.league)
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.clubs c ON c.id = a.club_id
    LEFT JOIN public.matches m ON m.club_id = c.id GROUP BY c.id ORDER BY c.name;
$$;

CREATE FUNCTION fpf_member.club(p_member_id bigint, p_club_id bigint)
RETURNS TABLE (id bigint, name text, created_at text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.id, c.name, c.created_at
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.clubs c ON c.id = a.club_id WHERE c.id = p_club_id;
$$;

CREATE FUNCTION fpf_member.leagues(p_member_id bigint, p_club_id bigint)
RETURNS TABLE (league text, matches bigint, first text, last text, possible_minutes bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.league, count(*), min(m.match_date), max(m.match_date), sum(m.nominal + m.s1 + m.s2)
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.matches m ON m.club_id = a.club_id
    WHERE m.club_id = p_club_id GROUP BY m.league ORDER BY m.league;
$$;

CREATE FUNCTION fpf_member.metric_rows(p_member_id bigint, p_club_id bigint, p_league text)
RETURNS TABLE (player_id bigint, player_name text, league text, match_id bigint, status text,
               minutes integer, goals integer, yellows integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT p.player_id, pl.display_name, m.league, p.match_id, p.status, p.minutes, p.goals, p.yellows
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.matches m ON m.club_id = a.club_id
    JOIN public.participations p ON p.match_id = m.id JOIN public.players pl ON pl.id = p.player_id
    WHERE m.club_id = p_club_id AND (p_league IS NULL OR m.league = p_league);
$$;

CREATE FUNCTION fpf_member.match_infos(p_member_id bigint, p_club_id bigint, p_league text)
RETURNS TABLE (id bigint, league text, date text, opponent text, duration integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.id, m.league, m.match_date, CASE m.side WHEN 'home' THEN m.away ELSE m.home END, m.nominal + m.s1 + m.s2
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.matches m ON m.club_id = a.club_id
    WHERE m.club_id = p_club_id AND (p_league IS NULL OR m.league = p_league) ORDER BY m.match_date, m.id;
$$;

REVOKE ALL ON SCHEMA fpf_member FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA fpf_member FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA fpf_member FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA fpf_member FROM PUBLIC;
