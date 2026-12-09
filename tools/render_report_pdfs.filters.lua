-- pandoc Lua filter for tools/render_report_pdfs.sh (beside this file), LaTeX output only. Two passes, in order:
--
-- visibility: public
--
-- 1. Table: a table's column widths follow how much text each column holds (square root of its
--    character count), instead of pandoc's equal widths for a pipe table, and no column is narrower
--    than its longest unbreakable word, so a one-word column does not take the width of a column of
--    sentences and a parameter name does not run into its neighbour. This pass runs FIRST: after
--    pass 2 the inline code is raw LaTeX, which pandoc.utils.stringify reads as empty.
-- 2. Code: inline code may break after / _ . - : with no hyphen inserted, so a long file path wraps
--    inside its table cell or line instead of running into the next column or off the page.
--
-- Author: Jing Tao with Claude

local CHARS_PER_LINE = 100   -- footnotesize characters across the text width, a conservative estimate
local SHARE = 0.97           -- of the text width, leaving room for the column separation

local function sizes(tbl, n)
  local chars, maxtok, longest = {}, {}, 0
  for i = 1, n do chars[i], maxtok[i] = 0, 0 end
  local function add(rows)
    for _, row in ipairs(rows) do
      for i, cell in ipairs(row.cells) do
        if i <= n then
          local text = pandoc.utils.stringify(cell.contents)
          chars[i] = chars[i] + #text
          if #text > longest then longest = #text end
          for tok in text:gmatch('[^%s/_%.%-:]+') do
            if #tok > maxtok[i] then maxtok[i] = #tok end
          end
        end
      end
    end
  end
  add(tbl.head.rows)
  for _, body in ipairs(tbl.bodies) do add(body.body) end
  return chars, maxtok, longest
end

local function Table(tbl)
  if not FORMAT:match('latex') then return nil end
  local n = #tbl.colspecs
  if n < 2 then return nil end
  local chars, maxtok, longest = sizes(tbl, n)
  if longest < 40 then return nil end   -- a short table keeps pandoc's natural widths
  local natural, floor, pinned = {}, {}, {}
  for i = 1, n do
    natural[i] = math.sqrt(math.max(chars[i], 1))
    floor[i] = (maxtok[i] + 1.5) / CHARS_PER_LINE
  end
  -- Give each pinned column its floor, share the rest by natural weight, and repeat until no column
  -- falls below its floor.
  local widths = {}
  for _ = 1, n do
    local left, weight = SHARE, 0
    for i = 1, n do
      if pinned[i] then left = left - floor[i] else weight = weight + natural[i] end
    end
    local changed = false
    for i = 1, n do
      if pinned[i] then
        widths[i] = floor[i]
      else
        widths[i] = left * natural[i] / weight
        if widths[i] < floor[i] then pinned[i], changed = true, true end
      end
    end
    if not changed then break end
  end
  for i = 1, n do tbl.colspecs[i] = {tbl.colspecs[i][1], widths[i]} end
  return tbl
end

local ESC = {
  ['\\'] = '\\textbackslash{}', ['{'] = '\\{', ['}'] = '\\}', ['$'] = '\\$', ['&'] = '\\&',
  ['#'] = '\\#', ['^'] = '\\textasciicircum{}', ['_'] = '\\_', ['%'] = '\\%', ['~'] = '\\textasciitilde{}',
}

local function Code(el)
  if not FORMAT:match('latex') then return nil end
  local s = el.text:gsub('[\\{}$&#^_%%~]', ESC)
  s = s:gsub('([/%.%-:])', '%1\\allowbreak{}')
  s = s:gsub('\\_', '\\_\\allowbreak{}')
  return pandoc.RawInline('latex', '\\texttt{' .. s .. '}')
end

return { {Table = Table}, {Code = Code} }
