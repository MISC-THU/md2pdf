function Table(tbl)
  local widths, total = {}, 0
  for i in ipairs(tbl.colspecs) do widths[i] = 2 end
  local function measure(rows, header)
    for _, row in ipairs(rows) do
      for i, cell in ipairs(row.cells) do
        local n = utf8.len(pandoc.utils.stringify(cell.contents))
        widths[i] = math.max(widths[i], math.min(n, 100))
        if header then
          for _, block in ipairs(cell.contents) do
            if block.t == 'Plain' or block.t == 'Para' then
              block.content:insert(1, pandoc.RawInline('latex', '\\sffamily\\bfseries\\color{Ink} '))
            end
          end
        end
      end
    end
  end
  measure(tbl.head.rows, true)
  for _, body in ipairs(tbl.bodies) do
    measure(body.head, false)
    measure(body.body, false)
  end
  measure(tbl.foot.rows, false)
  for i, n in ipairs(widths) do
    widths[i] = math.sqrt(n)
    total = total + widths[i]
  end
  local specs = tbl.colspecs
  for i, spec in ipairs(specs) do spec[2] = widths[i] / total end
  tbl.colspecs = specs
  return tbl
end

function HorizontalRule()
  return pandoc.RawBlock('latex', '\\docdivider')
end

function Code(el)
  if #el.text < 12 or el.text:find('%s') then return end
  local out, part = pandoc.Inlines{}, ''
  for _, c in utf8.codes(el.text) do
    part = part .. utf8.char(c)
    if part:match('[-_/]$') or utf8.len(part) >= 18 then
      out:insert(pandoc.Code(part))
      out:insert(pandoc.RawInline('latex', '\\penalty500{}'))
      part = ''
    end
  end
  if part ~= '' then out:insert(pandoc.Code(part)) end
  return out
end

function Para(p)
  if #p.content == 1 and p.content[1].t == 'Strong' then
    return {pandoc.RawBlock('latex', '\\Needspace{4\\baselineskip}'), p}
  end
  if p.content[1] and p.content[1].t == 'Strong' then
    local fields = 1
    for i = 2, #p.content - 1 do
      if p.content[i].t == 'SoftBreak' and p.content[i + 1].t == 'Strong' then
        p.content[i] = pandoc.LineBreak()
        fields = fields + 1
      end
    end
    if fields > 1 then
      return {pandoc.RawBlock('latex', '\\begingroup\\small\\raggedright'), p,
              pandoc.RawBlock('latex', '\\par\\endgroup')}
    end
  end
end
