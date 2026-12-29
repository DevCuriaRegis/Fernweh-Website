"""Index trained ranks of single-point abilities as aliases of their talent.

Only an enabled learned spell with a complete rank chain may stand for its root.
The spellbook rank is never the number of points spent. Independent of spec slots.
"""
def compile_aliases(talents, rows):
    """Rows are [spell, previous, first, rank, prerequisite] from spell_chain."""
    chains = {}
    for row in rows:
        if (not isinstance(row, (list, tuple)) or len(row) != 5
                or any(type(n) is not int or not 0 <= n <= 0xffffffff for n in row)):
            raise ValueError('Invalid spell chain entry')
        spell, prev, first, rank, required = row
        if not spell or not first or not 1 <= rank <= 255 or spell in chains:
            raise ValueError('Invalid or duplicate spell rank')
        chains[spell] = (prev, first, rank, required)

    aliases = {}
    for spell, (_, first, rank, _) in chains.items():
        root = talents.get(str(first))
        if not root or len(root) != 7 or tuple(root[2:4]) != (1, 1) or rank == 1:
            continue
        current = spell
        for step in range(rank, 1, -1):
            if str(current) in talents or current not in chains:
                break
            prev, family, position, required = chains[current]
            if family != first or position != step or required:
                break
            current = prev
        else:
            if current == first and chains.get(first) == (0, first, 1, 0):
                aliases[str(spell)] = str(first)
    return aliases


def resolve(talents, aliases, rows):
    """One maximum rank per talent, scoped by the caller to one character and spec."""
    ranks = {}
    for row in rows:
        if row.get('disabled', 0):
            continue
        key = str(row['spell'])
        talent = talents.get(key)
        if talent is None and key in aliases:
            talent = talents[aliases[key]]
        if not talent or len(talent) != 7:
            continue
        node = talent[0]
        if node not in ranks or talent[2] > ranks[node][2]:
            ranks[node] = talent
    return ranks
