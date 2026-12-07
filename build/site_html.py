"""Read document structure without reserializing hand-maintained HTML."""
from html.parser import HTMLParser


class SiteHTML(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.offsets = [0]
        for line in source.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.stack = []
        self.elements = {}
        self.scripts = []
        self.links = []
        self.meta_properties = {}
        self.feed(source)

    def position_offset(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta' and attrs.get('property') and attrs.get('content'):
            self.meta_properties.setdefault(attrs['property'], attrs['content'])
        if tag == 'script' and attrs.get('src'):
            self.scripts.append(attrs['src'])
        if tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                       'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.stack.append((tag, attrs.get('id'), self.position_offset()))

    def handle_startendtag(self, tag, attrs):
        if tag == 'meta':
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                _, element_id, start = self.stack[i]
                if element_id:
                    end = self.source.index('>', self.position_offset()) + 1
                    self.elements[element_id] = self.source[start:end]
                del self.stack[i:]
                break
