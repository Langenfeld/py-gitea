"""Offline tests for detecting changed fields of api objects (no gitea instance needed)."""

from types import SimpleNamespace

from gitea.apiobject import BranchProtection, Milestone, User


class FakeGitea:
    def __init__(self):
        self.patches = []

    def requests_get(self, endpoint, params=None, sudo=None):
        name = endpoint.rsplit("/", 1)[-1]
        return {"id": len(name), "login": name, "username": name}

    def requests_patch(self, url, data=None):
        self.patches.append((url, data))
        return {}


def make_protection(gitea):
    result = {
        "rule_name": "main",
        "branch_name": "main",
        "approvals_whitelist_teams": ["team-a"],
        "approvals_whitelist_username": ["alice"],
        "status_check_contexts": [],
        "required_approvals": 1,
    }
    repo = SimpleNamespace(owner="some-owner", name="some-repo")
    return BranchProtection.parse_response(gitea, result, {"repo": repo})


def test_unchanged_object_has_no_dirty_fields():
    protection = make_protection(FakeGitea())
    assert protection.get_dirty_fields() == {}


def test_in_place_list_edit_is_dirty():
    protection = make_protection(FakeGitea())
    protection.approvals_whitelist_teams.append("team-b")
    protection.status_check_contexts.append("ci/test")
    assert protection.get_dirty_fields() == {
        "approvals_whitelist_teams": ["team-a", "team-b"],
        "status_check_contexts": ["ci/test"],
    }


def test_in_place_list_edit_is_committed_once():
    gitea = FakeGitea()
    protection = make_protection(gitea)
    protection.approvals_whitelist_teams.append("team-b")
    protection.commit()
    assert gitea.patches == [
        ("/repos/some-owner/some-repo/branch_protections/main", {"approvals_whitelist_teams": ["team-a", "team-b"]})
    ]
    # after a commit, the committed state is no longer dirty
    assert protection.get_dirty_fields() == {}


def test_setting_a_field_after_commit():
    gitea = FakeGitea()
    protection = make_protection(gitea)
    protection.required_approvals = 2
    protection.commit()
    protection.required_approvals = 3
    assert protection.get_dirty_fields() == {"required_approvals": 3}


def test_in_place_user_list_edit_is_committed_as_logins():
    gitea = FakeGitea()
    protection = make_protection(gitea)
    protection.approvals_whitelist_username.append(User.request(gitea, "bobby"))
    protection.commit()
    assert gitea.patches == [
        ("/repos/some-owner/some-repo/branch_protections/main", {"approvals_whitelist_username": ["alice", "bobby"]})
    ]


def test_setting_a_field_after_commit_on_other_objects():
    gitea = FakeGitea()
    repo = SimpleNamespace(owner="some-owner", name="some-repo")
    milestone = Milestone.parse_response(gitea, {"id": 1, "title": "v1"}, {"repo": repo})
    milestone.title = "v2"
    milestone.commit()
    milestone.title = "v3"
    assert milestone.get_dirty_fields() == {"title": "v3"}
