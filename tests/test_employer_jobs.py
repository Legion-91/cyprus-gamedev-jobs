from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from collect_jobs import Source, collect_source, merge


def source_for(company, url):
    return Source("test", company, url, "html", "html_list", "")


def collect_fixture(source, pages):
    with patch("collect_jobs.get") as fetch:
        def reply(session, url):
            page = pages[url]
            if isinstance(page, tuple):
                return SimpleNamespace(url=page[0], text=page[1])
            return SimpleNamespace(url=url, text=page)

        fetch.side_effect = reply
        ok, rows, error = collect_source(source)
        return ok, rows, error, [entry.args[1] for entry in fetch.call_args_list]


class EmployerJobTests(TestCase):
    def test_ab_games_collects_localized_role_not_policy_or_redirect(self):
        board = "https://ab-games.com/en/"
        role = board + "jobs/game-designer-ai-native/"
        privacy = board + "agreement/"
        redirect = board + "jobs/old/"
        pages = {
            board: f'<a href="{privacy}">Privacy Policy</a><a href="{role}">Game Designer</a><a href="{redirect}">Old</a>',
            role: '''
                <h1 class="vacancy-header__position">Game Designer (AI-native)</h1>
                <div class="vacancy-header__cities">
                    <span class="vacancy-header__city">Remote</span>
                    <span class="vacancy-header__city">Лімассол</span>
                </div>
                <p>Запрошуємо до команди.</p>
                <form class="cv-form" data-location="vacancy-page"></form>
            ''',
            redirect: (privacy, "<h1>Privacy Policy</h1><p>When applying for a job</p>"),
        }
        source = source_for("AB Games", board)
        ok, rows, error, calls = collect_fixture(source, pages)
        self.assertTrue(ok, error)
        self.assertEqual(calls, [board, role, redirect])
        self.assertEqual([(r["url"], r["title"], r["location"]) for r in rows],
                         [(role, "Game Designer (AI-native)", "Remote | Limassol")])
        existing = {"policy": {"job_id": "policy", "company_id": "test", "title": "Privacy Policy", "active": "true"}}
        merged = merge(existing, {"test": rows}, {"test"})
        self.assertEqual([(r["title"], r["active"]) for r in merged],
                         [("Game Designer (AI-native)", "true"), ("Privacy Policy", "false")])

    def test_outfit7_uses_role_locations_and_ignores_talent_pools(self):
        root = "https://outfit7.com"
        board = root + "/careers/jobs"
        role = root + "/jobs/head-of-analytics-8029633003"
        unknown_location = root + "/jobs/other-1234"
        pool = root + "/prospects/talent-pool"
        pages = {
            board: f'<a href="{role}">Role</a><a href="{pool}">Talent pool</a><a href="{unknown_location}">Other</a>',
            role: '''
                <header class="location-navigation">Home Careers Open Menu</header>
                <h1>Head of Analytics</h1>
                <div><h3>Locations</h3><!--[-->
                    <div><svg></svg>Limassol, Cyprus</div>
                    <div><svg></svg>Ljubljana, Slovenia</div><!--]-->
                </div>
                <div><h3>Recruiter</h3><div>Not a location</div></div>
            ''',
            unknown_location: '<header class="location-navigation">Open Menu</header><h1>Other role</h1>',
        }
        source = source_for("Outfit7", board)
        ok, rows, error, calls = collect_fixture(source, pages)
        self.assertTrue(ok, error)
        self.assertEqual(calls, [board, role, unknown_location])
        self.assertEqual([(r["url"], r["location"]) for r in rows],
                         [(role, "Limassol, Cyprus | Ljubljana, Slovenia"), (unknown_location, "")])
