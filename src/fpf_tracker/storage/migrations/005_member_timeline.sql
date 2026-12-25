-- New names, so the members' code already deployed keeps its functions (and can be rolled back to).
CREATE FUNCTION fpf_member.metric_rows_v2(p_member_id bigint, p_club_id bigint, p_league text)
RETURNS TABLE (player_id bigint, player_name text, league text, match_id bigint, status text,
               minutes integer, goals integer, yellows integer,
               minute_in integer, minute_out integer, red integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT p.player_id, pl.display_name, m.league, p.match_id, p.status, p.minutes, p.goals, p.yellows,
           p.minute_in, p.minute_out, p.red
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.matches m ON m.club_id = a.club_id
    JOIN public.participations p ON p.match_id = m.id JOIN public.players pl ON pl.id = p.player_id
    WHERE m.club_id = p_club_id AND (p_league IS NULL OR m.league = p_league);
$$;

CREATE FUNCTION fpf_member.match_infos_v2(p_member_id bigint, p_club_id bigint, p_league text)
RETURNS TABLE (id bigint, league text, date text, opponent text, duration integer, half_end integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.id, m.league, m.match_date, CASE m.side WHEN 'home' THEN m.away ELSE m.home END,
           m.nominal + m.s1 + m.s2, m.nominal / 2 + m.s1
    FROM fpf_member.active_clubs(p_member_id) a JOIN public.matches m ON m.club_id = a.club_id
    WHERE m.club_id = p_club_id AND (p_league IS NULL OR m.league = p_league) ORDER BY m.match_date, m.id;
$$;

REVOKE ALL ON FUNCTION fpf_member.metric_rows_v2(bigint, bigint, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION fpf_member.match_infos_v2(bigint, bigint, text) FROM PUBLIC;
