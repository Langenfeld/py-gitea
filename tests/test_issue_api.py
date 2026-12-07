from datetime import datetime
from unittest import TestCase

from typing import Final

from pygments.lexers import q

from utils import suid

from gitea import (
    Gitea,
    User,
    Organization,
    Team,
    Repository,
    Issue,
    Milestone,
    MigrationServices,
)
from utils import generate_random_color


class BasicGiteaFunctions(TestCase):
    def setUp(self):
        self.test_org_name = "org_public_" + suid()
        self.test_user_name = "user_" + suid()
        self.test_team_name = "team_" + suid()  # team names seem to have a rather low max lenght
        self.test_repo_name = "repo_" + suid()
        # get admin gitea instance to set up tests
        try:
            g = Gitea("http://localhost:3000", open(".token", "r").read().strip())
            print("Gitea Version: " + g.get_version())
            print("API-Token belongs to user: " + g.get_user().username)
        except:
            assert False, "Gitea could not load. \
                    - Instance running at http://localhost:3000 \
                    - Token at .token   \
                        ?"
        self.g = g
        self.user = g.create_user(
            self.test_user_name, f"{self.test_user_name}@example.org", "asdas.passwd", send_notify=False
        )
        self.org = g.create_org(self.user, self.test_org_name, "some-desc", "loc")
        self.repo = g.create_repo(self.org, self.test_repo_name, "user owned repo")

    def test_change_issue(self):
        repo = self.org.get_repositories()[0]
        ms_title = "othermilestone"
        issue = Issue.create_issue(self.g, repo, "IssueTestissue with Testinput", "asdf2332")
        new_body = "some new description with some more of that char stuff :)"
        issue.body = new_body
        issue.commit()
        number = issue.number
        del issue
        issue2 = Issue.request(self.g, self.org.username, repo.name, number)
        assert issue2.body == new_body
        milestone = repo.create_milestone(ms_title, "this is only a teststone2")
        issue2.milestone = milestone
        issue2.commit()
        del issue2
        issue3 = Issue.request(self.g, self.org.username, repo.name, number)
        assert issue3.milestone is not None
        assert issue3.milestone.description == "this is only a teststone2"
        issues = repo.get_issues()
        assert len([issue for issue in issues if issue.milestone is not None and issue.milestone.title == ms_title]) > 0

    def test_create_issue(self):
        issue = Issue.create_issue(self.g, self.repo, "TestIssue", "Body text with this issue")
        assert issue.state == Issue.OPENED
        assert issue.title == "TestIssue"
        assert issue.body == "Body text with this issue"

    # TODO: fix issue creation O.o
    # def test_create_repo_issue(self):
    #    test_repo_name = f"test_repo_{suid()}"
    #    repo = self.g.create_repo(self.user, test_repo_name, "user owned repo")
    #    title = "Another test issue"
    #    repo.create_issue(title, {self.user}, "long string to describe the issue")
    #    self.assertIn(title, [i.title for i in self.repo.get_issues()])
    #    self.assertIn(self.user, {i.title:i for i in self.repo.get_issues()}[title].assignees)

    def test_comment_issue(self):
        issue = Issue.create_issue(self.g, self.repo, "TestIssue", "Body text with this issue")
        issue.add_comment("This is a story of")
        issue.add_comment("a little comment that")
        issue.add_comment("""wanted to be multi
        lined 
        and long.""")
        comment = issue.get_comments()
        self.assertEqual(len(comment), 3)

    def test_comment_time_line(self):
        issue = Issue.create_issue(self.g, self.repo, "TestIssue", "Body text with this issue")
        issue.add_comment("This is a story of")
        issue.add_time(300, datetime.now() , self.user)
        issue.add_comment("a little comment that")
        issue.add_comment("""wanted to be multi
        lined 
        and long.""")
        comment = issue.get_timeline_events()
        self.assertEqual(len(comment), 4)

    def test_issue_time(self):
        issue = Issue.create_issue(self.g, self.repo, "TestTimeIssue", "Body text with this issue")
        issue.add_time(10, datetime.now() , self.user)
        issue.add_time(20, datetime.now(), self.user)
        del issue
        issues = {i.title: i for i in self.repo.get_issues()}
        assert "TestTimeIssue" in issues
        i = issues["TestTimeIssue"]
        times = i.get_times()
        assert times
        assert len(times) == 2
        assert i.get_time_sum(self.user) == 30


    def test_create_repo_labels(self):
        for i in range(0, 3):
            self.repo.create_label(f"label-{i}", generate_random_color())
        repot = self.org.get_repository(self.test_repo_name)
        labels = repot.get_labels()
        label_names = [l.name for l in labels]
        for i in range(0, 3):
            assert f"label-{i}" in label_names
        title: Final[str] = "Label Test"
        issue = Issue.create_issue(self.g, self.repo, title, "Dis is a label test")
        issue.set_labels([labels[1]])
        issuet = {i.title: i for i in self.repo.get_issues()}
        assert title in issuet
        assert labels[1] in issuet[title].labels

    def test_create_org_labels(self):
        for i in range(0, 3):
            self.org.create_label(f"label-{i}", generate_random_color())
        orgt = Organization.request(self.g, self.test_org_name)
        labels = orgt.get_labels()
        label_names = [l.name for l in labels]
        for i in range(0, 3):
            assert f"label-{i}" in label_names
