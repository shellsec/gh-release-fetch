"""Selection-scoped copy commands shared by project lists."""
import re
from tools.gui_language import tr


def select_target(table, iid):
    if iid not in table.selection():
        table.selection_set(iid)
    table.focus(iid)
    table.focus_set()


def project(repo="", identifier="", name="", page=""):
    url = "https://github.com/" + repo if repo else ""
    short = re.split(r"\s*[（(]", name, 1)[0].strip()
    return (identifier or repo, short or repo.split("/")[-1] or identifier,
            page, url, url + "/releases" if url else "")


class CopyMenu:
    def __init__(self, table, resolve):
        self.table = table
        self.resolve = resolve
        table.configure(selectmode="extended")
        table.bind("<Control-c>", self.copy_ids)
        if table.tk.call("tk", "windowingsystem") == "aqua":
            table.bind("<Command-c>", self.copy_ids)

    def rows(self):
        return [self.resolve(i) for i in self.table.selection()]

    def copy(self, text):
        if text:
            self.table.clipboard_clear()
            self.table.clipboard_append(text)

    @staticmethod
    def lines(rows, column):
        unique = {}
        for row in rows:
            value = row[column]
            if value:
                key = value.casefold() if column in (3, 4) or (
                    column == 0 and row[3].endswith("/" + value)) else value
                unique.setdefault(key, value)
        return "\n".join(unique.values())

    def copy_ids(self, event):
        self.copy(self.lines(self.rows(), 0))
        return "break"

    def actions(self):
        rows = self.rows()
        actions = []
        for index, label in enumerate(("复制仓库 / ID", "复制名称", "复制链接", "复制项目链接", "复制发布页链接")):
            if index == 2 and all(not r[2] or r[2] == r[3] for r in rows):
                continue
            text = self.lines(rows, index)
            if text:
                actions.append((tr(label), lambda value=text: self.copy(value)))
        return actions

    def populate(self, menu):
        for label, command in self.actions():
            menu.add_command(label=label, command=command)
