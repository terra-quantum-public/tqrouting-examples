-- Urban car profile for the grocery delivery-slots use case.
-- Wraps the stock OSRM car profile that ships in the Docker image (Project OSRM,
-- BSD-2-Clause) and swaps in the "urban" speed table of Cartoway's
-- osrm-profiles-car (MIT, https://github.com/cartoway/osrm-profiles-car).
-- SPEED_FACTOR (environment variable, default 1.0) scales every speed: the
-- single calibration knob of the experiment.
--
-- The speed table and the 0.65 maxspeed reduction come from cartoway/osrm-profiles-car:
--   Copyright (c) 2018 Project OSRM Contributors, Mapotempo
--   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
--   associated documentation files (the "Software"), to deal in the Software without restriction,
--   including without limitation the rights to use, copy, modify, merge, publish, distribute,
--   sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
--   furnished to do so, subject to the following conditions: The above copyright notice and this
--   permission notice shall be included in all copies or substantial portions of the Software.
--   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
--   NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
--   NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
--   OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
--   CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

package.path = '/opt/?.lua;' .. package.path
local stock = dofile('/opt/car.lua')

local SPEED_FACTOR = tonumber(os.getenv('SPEED_FACTOR') or '1.0')

-- km/h, Cartoway speeds_urban
local URBAN_SPEEDS = {
  motorway = 90, motorway_link = 45, trunk = 75, trunk_link = 37,
  primary = 33, primary_link = 15, secondary = 28, secondary_link = 14,
  tertiary = 24, tertiary_link = 12, unclassified = 22, residential = 21,
  living_street = 13, service = 13,
}
-- Posted limits map to about 0.65 of themselves in town (Cartoway: 50 -> 33, 30 -> 19, 20 -> 13 km/h).
local URBAN_MAXSPEED_REDUCTION = 0.65
local URBAN_DEFAULT_SPEED = 13

local function setup()
  local profile = stock.setup()
  for highway, speed in pairs(URBAN_SPEEDS) do
    profile.speeds.highway[highway] = speed * SPEED_FACTOR
  end
  profile.speed_reduction = URBAN_MAXSPEED_REDUCTION * SPEED_FACTOR
  profile.default_speed = URBAN_DEFAULT_SPEED * SPEED_FACTOR
  return profile
end

return {
  setup = setup,
  process_way = stock.process_way,
  process_node = stock.process_node,
  process_turn = stock.process_turn,
}
